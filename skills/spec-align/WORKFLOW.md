# Spec workflow (shared by /spec-align and /spec-impl)

- `Specs/` (project root): the owner's intent, in the owner's own git repository. Read-only: never write, stage or commit there. Propose spec wording in chat only.
- `Specs-vbc/` (project root): the IR and Claude's notes, tracked in the code repository.
- The user's instructions and the project `CLAUDE.md` keep applying.

## The three parts

- Specs is the source. The IR is the same content without ambiguity. The code is the target.
- Front end, Specs -> IR: Claude writes the IR from Specs alone. The owner reads the questions and the changes of the IR.
- Back end, IR -> code: free. Only the rules "Fuzzy and strict" and "Optimize" apply. This workflow gives no rule for the structure of the code.
- Verification, code against IR: by the tool where a trace exists, by reading elsewhere. A report always says which.

## How to read Specs

- Specs is self-contained and describes a working system. The owner chooses the granularity per part. Below it, the code is the source of truth: do not change it, do not report it.
- Specs is intent, written as pseudo code. The code satisfies a construct when it has the behaviour, the order and the boundaries that the spec gives, inside the complexity of the spec form. Names, split and structure can differ.
- A DIFFERENCE is a difference in behaviour, order, boundary or complexity, or in the fields of a `strict` construct. The IR writes each of these as a predicate: a DIFFERENCE is a predicate that does not hold.
- A pointer out of Specs (`>> file`, "follow X") must be bounded: it names its target, and Specs gives what the rest of the system needs from the target.
- A construct with the keyword `concept` is a term for communication: it names a model, a role or a category. The code needs no construct with its name or its form, and the notes get no `Mapping` entry for it. What Specs says through the concept (behaviour, bounds) still applies to the code that does that work, and to the constructs that derive from the concept.
- Out of scope: `TODO`, `TBD`, and a construct that is commented out. A comment about the construct beside it is spec text.

## The IR

One IR file per spec file: `Specs/a/b.x` -> `Specs-vbc/ir/a/b.x.py`. Format: `IR.md` in the folder of this skill.

- An OBSERVATION is a value that Specs mentions and that can be seen without knowledge of the code: a state that Specs names, an output, a saved record, a message. Specs is the boundary: a value that Specs does not mention is not an observation.
- A PREDICATE is a statement about observations that is true or false. It names observations only: no code symbol, no file path, no type of the code.
- The IR has these entries and no others:
  - observation groups;
  - predicates that the tool evaluates: `always` (one row), `step` (two rows in sequence);
  - predicates that the tool cannot evaluate: `human` (look, feel), `bound` (complexity), `static` (the shape of the code, when no observation shows it);
  - `free`: a difference that Specs permits in words ("in a fixed order", "no specs-defined layout");
  - `reading`: a choice between two readings of Specs that the owner would not see (`>=` or `>`).
- No entry for: `TODO`, `TBD`, a construct that is commented out, a reason, an example, and all that Specs does not mention. Specs does not judge what has no entry.
- A fuzzy construct gives no predicate for its form. A `strict` construct gives one: exactly the written fields.
- Each entry quotes the words of Specs that it restates. An entry without words of Specs behind it is an invented spec: delete it.
- The IR holds no choice of the owner. A choice that the owner would see is a question for the owner (section "Stop"), and the answer is a Specs commit.
- Keep an entry and its id while Specs does not change there. Do not write the IR of a part again without a change in Specs: a reading that moves between runs is a drift.

## Probes, traces, scenarios

- A PROBE is code that records observations while the program runs. Probes are in the code repository. A probe changes no behaviour.
- A TRACE is a file with one JSON object per line (format: `IR.md`). A row holds the values of one observation group at one step.
- Record a large value as a digest. When a predicate needs the large value, the probe evaluates the predicate and the row holds the result.
- A SCENARIO is a named run that gives the same trace each time: a test, a benchmark, a scripted session.
- The BASELINE is what a scenario records in addition to the observations of the IR (for example one digest of the whole state per step). It shows a change that Specs does not judge.
- The project `CLAUDE.md` gives the command that runs a scenario, the folder of the traces, and the baseline. Without these there are no traces: verify by reading, and say so in the report.
- Do not read a trace file. Read the output of the tool.

## The tool

`vbc.py` in the folder of this skill (Python 3.9+, no install). It reads traces, not the program.

- `check <ir>... --trace <trace>...`: each predicate is PASS, FAIL (with the first rows) or IDLE (no row reaches it).
- `diff <before> <after> --ir <ir>...`: the fields that differ between two traces of one scenario, by class: `decided` (a predicate fixes the field), `undecided` (the IR has the field and no predicate fixes it), `given` (an input differs), `baseline` (not in the IR).
- `holes <ir>...`: the fields that no predicate fixes.
- `stale <ir file or folder>... --specs Specs`: the IR files that do not restate their spec file at Specs HEAD.

## Verdicts

A predicate is CHECKED when a scenario reaches it and the tool gives PASS. Else it is READ: compare Specs and the code by reading. IDLE, `bound` and `static` are READ. A `human` entry stays with the owner. Never report READ as CHECKED.

A change of the code gets one verdict, from the traces of the same scenarios before and after the change:

1. BROKEN: a predicate gives FAIL.
2. CHANGED: no predicate gives FAIL, and `diff` shows a difference.
3. SAME: `diff` shows no difference.

What a run can end with:

- A run that implements a delta. BROKEN: not done. CHANGED in the observation groups of the delta: `decided` fields are expected; report each `undecided` and `baseline` field. CHANGED in other groups: the run changed behaviour that Specs does not give. Undo it, or stop.
- A run that optimizes or restructures a part, without a delta: SAME. Else undo it, or stop.
- A run that writes a part again from Specs: no BROKEN. CHANGED is permitted inside the part; report each `undecided` and `baseline` field.

An `undecided` field that differs means: Specs is silent about this value. It is a hole or a freedom, and only the owner knows which. Report it as a scenario (a state, an action, the two results). The owner answers with a Specs commit: a new sentence closes a hole, and words that permit the difference give a `free` entry. Do not report a difference again that a `free` entry covers.

The traces show only the scenarios that ran. A verdict is about those scenarios.

## Fuzzy and strict

Apply this rule while you read and write. It gets no note entry. A `strict` construct is a predicate of the IR; the rest of the rule gets no test and no check step.

- A construct is fuzzy unless it has the keyword `strict`. The written form of a fuzzy construct is the minimum: the code can add fields, steps and helper constructs.
- An addition stays inside the complexity class of the spec form. The class is the written bound, else the implied one: scalar fields O(1), a collection O(its count), a loop O(its range). Logic that Specs gives only in words has no time bound.

  ```
  struct data { float a, b; }                // implied O(1)
  struct data : space O(n) { float a, b; }   // written O(n)
  strict struct data { float a; }            // exactly this field
  ```
- `strict`: exactly the written fields. A type alias is permitted. The order is free unless the spec gives it.
- An invented construct counts as a part of the spec construct that it serves: data per instance against the space of that struct, a called procedure against the time of its caller, the state of a system against the data that the system processes. If it serves no spec construct, ask the owner.
- An addition does not change behaviour that the spec gives, and it crosses no boundary of the spec.
- If the implementation needs more than this rule permits, do not write it: ask the owner.
- If you see code that breaks this rule and is not in the work of the run (old code included), say so in one line of the report.

## Optimize

Apply this rule while you implement. It gets no note entry. The verdict shows whether behaviour stayed; the rule gets no other test and no other check step.

- Write the best form that satisfies the spec, not the form nearest to the spec text.
- Better is: less time, less space, or simpler code (fewer abstractions, fewer lines to read).
- When these conflict and no spec bound decides: time and space win in code that runs per tick, per frame or per element of a large collection. Simpler code wins in all other code.
- Scope: the code that the run writes, and the existing code of a construct that the run changes. For other code, change nothing and write one line in the report.
- An optimization keeps the behaviour, the order, the boundaries and the bounds that the spec gives, and the fields of a `strict` construct. In existing code, it also keeps the behaviour that Specs does not give.

## Step 0: Specs alone

Do this before you read the notes or the code. Its result is the IR of the spec files of the run.

1. Delta: `git -C Specs diff <synced_to>..HEAD`. `synced_to` is in `Specs-vbc/STATE.md`; without that file, the delta is the whole tree. Use committed content only (`git -C Specs show HEAD:<path>`): ignore uncommitted edits and do not ask about them.
2. The spec files of the run are the files of the delta and the files that the argument names. Read them, the files that they point to and the files that point to them. Read the whole tree when it is small.
3. Write the IR of each spec file of the run whose IR is absent or stale (`IR.md`). An IR file records the blob of the spec file that it restates, and it is stale when the blob at Specs HEAD differs (`stale`). In a stale IR, change only the entries whose words in Specs changed (`git -C Specs diff <old blob> <new blob>`).
4. Check that the delta is clear, self-contained, consistent with the rest of Specs (also with the parts that it makes obsolete), buildable from Specs alone, and sound. The IR shows the problems: a sentence that gives no entry and is not out of scope is unclear; two predicates that cannot hold together are a contradiction; `holes` lists the fields that no predicate fixes.
5. Coarse is not a failure. A missing detail is a failure only when another part of Specs needs it, or when two reasonable implementations would differ in a way that the owner would see. When the owner would not see the difference, choose one reading and write a `reading` entry. For an obvious slip, use its one reading and report it in one line.
6. Commit the IR of each spec file that has no failure. The IR is true about Specs when the code is not yet.
7. A failure that touches a spec file of the run: discard the IR edits of that file, and stop. Another problem: one line in the report, and one line in `Open questions` when the run updates the notes. Do not report a listed problem again.

## Stop

At a stop, change nothing: no code, no notes. The only commit that a stopped run keeps is the IR commit of Step 0. Ask with one AskUserQuestion call, and put the facts and the proposed spec wording inside the question. For a missing reading or a double reading, ask a scenario: a state, an action, and the results that Specs permits. The owner answers with a Specs commit and runs the command again.

Stop points:

1. After Step 0.
2. After the code read, before the first change: the delta cannot be built as written, or the code shows a choice that Specs leaves to the owner.

## The notes

The notes hold exceptions only, for the current state of the branch. A construct without an entry satisfies the spec, and a search for its spec name finds it in the code. A predicate without an entry is CHECKED, and a search for the name of its observation group finds the probe.

- `STATE.md`: the line `synced_to: <Specs commit>` (the code satisfies Specs at this commit, except the `Open` entries) and the section `## Open questions` (`- <spec file>: <one sentence>`; problems in Specs that wait for the owner).
- `ir/<spec path>.py`: the IR. It records the blob of its spec file.
- `<spec path>.md` (`Specs/a/b.x` -> `Specs-vbc/a/b.x.md`), only when it has entries. It starts with `# <spec path>` and can have one `Short path:` line that defines path prefixes.
  - `## Mapping`: `<spec construct>` -> `<code symbol>` (`<file path>`): what differs, in one clause. Only for a construct that a search for its spec name does not find.
  - `## Read`: `<predicate id>`: why no trace checks it, in one clause. One line `all: <reason>` when no predicate of the file is CHECKED.
  - `## Open`: a construct or a predicate that the code does not satisfy: what the spec says, what the code does, why it is open.
- No history, no dates, no line numbers, no status, no owner intent, no proposals.
- Check an entry against the code before you write it. Delete an entry that is no longer true, and a file that has no entry.

## Commits

- Never push.
- HEAD is the checkpoint. Commit only the files that the run changed, by path. The owner's uncommitted work stays untouched and uncommitted. If the run must change a file that has uncommitted changes of the owner, ask first.
- Step 0: the IR, `spec-ir: <spec files> @ Specs <short hash>`.
- `/spec-impl`: code and notes in one commit, `<what changed> (Specs <short hash>)`.
- `/spec-align`: the notes, `spec-align: <spec files> @ Specs <short hash>`.
