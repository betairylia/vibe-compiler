#!/usr/bin/env python3
"""vbc: check traces against an IR, compare traces, list undecided fields.

  python vbc.py check <ir.py>... --trace <trace.jsonl>...
  python vbc.py diff  <before.jsonl> <after.jsonl> [--ir <ir.py>...] [--tol 1e-9]
  python vbc.py holes <ir.py>...
  python vbc.py stale <ir file or folder>... --specs <Specs folder>

Exit codes: check 0 = no predicate fails, 1 = a predicate fails.
            diff  0 = same, 2 = changed.
            holes 0 = each decided field has a predicate, 3 = a field has none.
            stale 0 = each IR restates its spec file at Specs HEAD, 4 = an IR does not.

Python 3.9+, no dependencies. The IR format: IR.md beside this file.
"""
import argparse
import importlib.util
import json
import os
import subprocess
import sys
from collections import OrderedDict, defaultdict

sys.dont_write_bytecode = True  # no __pycache__ beside the IR files
RESERVED = ("src", "key", "t")

# ---------------------------------------------------------------- IR entries


class Obs:
    def __init__(self, name, fields, given):
        self.name, self.fields, self.given = name, tuple(fields), tuple(given)

    def __repr__(self):
        return "obs(%r)" % self.name


class Pred:
    def __init__(self, kind, o, fn, ev, fixes):
        self.kind, self.obs, self.fn, self.ev, self.fixes = kind, o, fn, ev, tuple(fixes)
        self.id = fn.__name__


class IR:
    def __init__(self, path):
        self.path = path
        self.spec = None
        self.obs = OrderedDict()
        self.preds, self.manual, self.freedoms, self.readings = [], [], [], []


_cur = None


def _ir():
    if _cur is None:
        raise RuntimeError("IR entries can be made only while vbc loads an IR file")
    return _cur


def _names(x):
    return tuple(x.split()) if isinstance(x, str) else tuple(x)


def spec(path, blob):
    """The spec file that this IR restates (path inside Specs), and the git blob of the file."""
    _ir().spec = (path, blob)


def obs(name, fields, given=()):
    """An observation group. `fields`: what Specs decides. `given`: inputs and
    parameters that the predicates read and that this spec file does not decide."""
    o = Obs(name, _names(fields), _names(given))
    bad = [f for f in o.fields + o.given if f in RESERVED or f == "ev"]
    if bad:
        raise ValueError("%s: reserved field name(s) %s" % (name, bad))
    _ir().obs[name] = o
    return o


def _pred(kind, o, ev, fixes):
    fixes = _names(fixes)
    unknown = [f for f in fixes if f not in o.fields]
    if unknown:
        raise ValueError("%s: fixes names unknown field(s) %s" % (o.name, unknown))

    def deco(fn):
        _ir().preds.append(Pred(kind, o, fn, ev, fixes))
        return fn

    return deco


def always(o, fixes=()):
    """Predicate of one row: fn(r). True, False, or None when it says nothing about the row."""
    return _pred("always", o, None, fixes)


def step(o, ev=None, fixes=()):
    """Predicate of two rows in sequence with the same key: fn(a, b).
    With `ev`, only the pairs where b.ev == ev."""
    return _pred("step", o, ev, fixes)


def human(id, text):
    _ir().manual.append(("human", id, text))


def bound(id, text):
    _ir().manual.append(("bound", id, text))


def static(id, text):
    _ir().manual.append(("static", id, text))


def free(id, text):
    _ir().freedoms.append((id, text))


def reading(id, text):
    _ir().readings.append((id, text))


# ------------------------------------------------------------------- helpers


def approx(x, y, tol=1e-6):
    return abs(x - y) <= tol * max(1.0, abs(x), abs(y))


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def same(a, b, *fields):
    """True when the named fields are equal in a and b.
    No names: each field that the observation group declares in `fields`."""
    names = fields or a._o.fields
    return all(a._d.get(k) == b._d.get(k) for k in names)


# -------------------------------------------------------------------- traces


class MissingField(Exception):
    pass


class Row:
    __slots__ = ("_d", "_o")

    def __init__(self, d, o):
        object.__setattr__(self, "_d", d)
        object.__setattr__(self, "_o", o)

    def __getattr__(self, k):
        try:
            return self._d[k]
        except KeyError:
            raise MissingField(k) from None

    def __repr__(self):
        s = json.dumps(self._d, ensure_ascii=False, separators=(",", ":"))
        return s if len(s) <= 240 else s[:237] + "..."


def load_trace(paths):
    """{src: {key: [row dict, ...] in t order}}"""
    out = defaultdict(lambda: defaultdict(list))
    for path in paths:
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                try:
                    d = json.loads(line)
                    src = d["src"]
                except (ValueError, KeyError, TypeError):
                    sys.exit("%s:%d: not a trace row (a JSON object with \"src\")" % (path, n))
                rows = out[src][str(d.get("key", ""))]
                d.setdefault("t", len(rows))
                rows.append(d)
    for groups in out.values():
        for rows in groups.values():
            rows.sort(key=lambda d: d["t"])
    return out


def load_ir(path, n=[0]):
    global _cur
    n[0] += 1
    sys.modules.setdefault("vbc", sys.modules[__name__])
    ir = IR(path)
    _cur = ir
    try:
        spec = importlib.util.spec_from_file_location("vbc_ir_%d" % n[0], path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        _cur = None
    return ir


# --------------------------------------------------------------------- check


def _eval(p, args):
    try:
        r = p.fn(*args)
    except MissingField as e:
        return False, "the row has no field %r" % e.args[0]
    except Exception as e:  # a predicate that raises is a failed predicate
        return False, "%s: %s" % (type(e).__name__, e)
    return (None if r is None else bool(r)), ""


def run_pred(p, trace):
    passed, fails = 0, []
    for key, rows in trace.get(p.obs.name, {}).items():
        rs = [Row(d, p.obs) for d in rows]
        if p.kind == "always":
            cases = [(r,) for r in rs]
        else:
            cases = [(a, b) for a, b in zip(rs, rs[1:]) if p.ev is None or b._d.get("ev") == p.ev]
        for args in cases:
            ok, why = _eval(p, args)
            if ok is None:
                continue
            if ok:
                passed += 1
            else:
                fails.append((key, args, why))
    return passed, fails


def cmd_check(a):
    trace = load_trace(a.trace)
    count = defaultdict(int)
    for path in a.ir:
        ir = load_ir(path)
        print("%s%s" % (path, ("  (%s @ %s)" % (ir.spec[0], ir.spec[1][:10])) if ir.spec else ""))
        for p in ir.preds:
            passed, fails = run_pred(p, trace)
            if fails:
                count["fail"] += 1
                key, args, why = fails[0]
                print("  FAIL  %-18s %d of %d rows; first: key=%s%s" % (
                    p.id, len(fails), passed + len(fails), key, ("  (" + why + ")") if why else ""))
                for r in args:
                    print("          %r" % r)
            elif passed:
                count["pass"] += 1
                print("  PASS  %-18s %d rows" % (p.id, passed))
            else:
                count["idle"] += 1
                print("  IDLE  %-18s no row reaches it" % p.id)
        for kind, id, text in ir.manual:
            count["manual"] += 1
            print("  MANUAL %-17s %s: %s" % (id, kind, text))
    print("summary: %d pass, %d fail, %d idle, %d manual" % (
        count["pass"], count["fail"], count["idle"], count["manual"]))
    return 1 if count["fail"] else 0


# ---------------------------------------------------------------------- diff


def _eq(x, y, tol):
    if isinstance(x, bool) or isinstance(y, bool):
        return x == y
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return abs(x - y) <= tol * max(1.0, abs(x), abs(y))
    return x == y


def classify(irs):
    """(src, field) -> 'decided' | 'undecided' | 'given' | 'baseline'"""
    table = {}
    for ir in irs:
        for o in ir.obs.values():
            fixed = {f for p in ir.preds if p.obs is o for f in p.fixes}
            for f in o.given:
                table[(o.name, f)] = "given"
            for f in o.fields:
                table[(o.name, f)] = "decided" if f in fixed else "undecided"
    return table


def cmd_diff(a):
    A, B = load_trace([a.before]), load_trace([a.after])
    table = classify([load_ir(p) for p in a.ir])
    changed = OrderedDict()  # (class, src, field) -> [count, first example]
    rows_only = defaultdict(int)
    for src in sorted(set(A) | set(B)):
        for key in sorted(set(A.get(src, {})) | set(B.get(src, {}))):
            ra = {d["t"]: d for d in A.get(src, {}).get(key, [])}
            rb = {d["t"]: d for d in B.get(src, {}).get(key, [])}
            rows_only[("before", src)] += len(set(ra) - set(rb))
            rows_only[("after", src)] += len(set(rb) - set(ra))
            for t in sorted(set(ra) & set(rb)):
                for f in sorted((set(ra[t]) | set(rb[t])) - set(RESERVED)):
                    x, y = ra[t].get(f), rb[t].get(f)
                    if _eq(x, y, a.tol):
                        continue
                    cls = table.get((src, f), "baseline")
                    e = changed.setdefault((cls, src, f), [0, (key, t, x, y)])
                    e[0] += 1
    extra = {k: v for k, v in rows_only.items() if v}
    if not changed and not extra:
        print("same")
        return 0
    notes = {
        "decided": "a predicate decides this field: run check",
        "undecided": "the IR has this field and no predicate decides it: Specs is silent",
        "given": "an input or a parameter differs: the two runs are not the same scenario",
        "baseline": "not in the IR: behaviour that Specs does not give",
    }
    for cls in ("decided", "undecided", "given", "baseline"):
        hits = [(k, v) for k, v in changed.items() if k[0] == cls]
        if not hits:
            continue
        print("%s (%s)" % (cls, notes[cls]))
        for (_, src, f), (n, (key, t, x, y)) in hits:
            print("  %s.%s  %d rows; first: key=%s t=%s  %s -> %s" % (
                src, f, n, key, t, json.dumps(x), json.dumps(y)))
    for (side, src), n in sorted(extra.items()):
        print("rows only in %s: %s  %d" % (side, src, n))
    print("changed")
    return 2


# --------------------------------------------------------------------- holes


def cmd_holes(a):
    found = 0
    for path in a.ir:
        ir = load_ir(path)
        table = classify([ir])
        for (src, f), cls in table.items():
            if cls == "undecided":
                found += 1
                print("%s: %s.%s has no predicate that fixes it" % (path, src, f))
        for o in ir.obs.values():
            if not any(p.obs is o for p in ir.preds):
                print("%s: %s has no predicate" % (path, o.name))
    if not found:
        print("each decided field has a predicate")
    return 3 if found else 0


# --------------------------------------------------------------------- stale


def cmd_stale(a):
    files = []
    for path in a.ir:
        if os.path.isdir(path):
            for root, _, names in os.walk(path):
                files += [os.path.join(root, n) for n in sorted(names) if n.endswith(".py")]
        else:
            files.append(path)
    bad = 0
    for path in sorted(files):
        ir = load_ir(path)
        if not ir.spec:
            bad += 1
            print("%s: no spec() entry" % path)
            continue
        sp, blob = ir.spec
        r = subprocess.run(["git", "-C", a.specs, "rev-parse", "--verify", "-q", "HEAD:" + sp],
                           capture_output=True, text=True)
        now = r.stdout.strip()
        if r.returncode != 0 or not now:
            bad += 1
            print("%s: %s is not in Specs HEAD" % (path, sp))
        elif len(blob) < 7 or not now.startswith(blob):
            bad += 1
            print("%s: stale. %s was %s and is %s" % (path, sp, blob[:10], now[:10]))
    print("%d IR file(s), %d stale" % (len(files), bad))
    return 4 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="vbc", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check", help="evaluate the predicates of IR files on traces")
    c.add_argument("ir", nargs="+")
    c.add_argument("--trace", nargs="+", required=True)
    c.set_defaults(fn=cmd_check)
    d = sub.add_parser("diff", help="compare the trace of one scenario before and after a change")
    d.add_argument("before")
    d.add_argument("after")
    d.add_argument("--ir", nargs="*", default=[])
    d.add_argument("--tol", type=float, default=1e-9)
    d.set_defaults(fn=cmd_diff)
    h = sub.add_parser("holes", help="list the decided fields that no predicate fixes")
    h.add_argument("ir", nargs="+")
    h.set_defaults(fn=cmd_holes)
    s = sub.add_parser("stale", help="list the IR files that do not restate their spec file at Specs HEAD")
    s.add_argument("ir", nargs="+")
    s.add_argument("--specs", required=True)
    s.set_defaults(fn=cmd_stale)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
