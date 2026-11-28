# IR format

The IR of a spec file is a Python file that `vbc.py` loads. Python is only the notation. The program can be in any language: the tool reads traces, not the program.

## Trace rows

A trace has one JSON object per line. A line that is empty or starts with `#` is ignored.

- `src`: the name of the observation group. Required.
- `key`: which instance (a player, an entity, a hand). Default: one instance.
- `t`: the step number inside (`src`, `key`). Default: the order in the file.
- `ev`: the event that gave this row, for a group that changes on events and not on each step.
- The other fields are the values: numbers, strings, booleans, short lists. A large value is a digest string.

A row whose `src` is no group of the IR is baseline. The same holds for a field that the group does not declare.

## Entries

```python
from vbc import spec, obs, always, step, human, bound, static, free, reading
from vbc import approx, clamp, same
```

| Entry | Meaning |
| --- | --- |
| `spec(path, blob)` | The spec file that this IR restates: its path inside Specs, and its blob (`git -C Specs rev-parse HEAD:<path>`). The first entry of each IR file. |
| `g = obs(name, fields, given=())` | An observation group. `fields`: the values that this spec file decides. `given`: inputs and parameters that the predicates read and that this spec file does not decide. |
| `@always(g, fixes=())`<br>`def id(r)` | A predicate of each row of the group. |
| `@step(g, ev=None, fixes=())`<br>`def id(a, b)` | A predicate of each two rows in sequence with the same `key`: `a` is the row before, `b` the row after. With `ev`, only the pairs where `b.ev == ev`. |
| `human(id, text)` | The owner checks it: look, feel. |
| `bound(id, text)` | A complexity or a budget. A benchmark checks it when the project has one. |
| `static(id, text)` | A statement about the shape of the code that no observation shows. |
| `free(id, text)` | A difference that Specs permits in words. |
| `reading(id, text)` | The reading that the IR uses where Specs has two and the owner would not see the difference. |

Helpers: `approx(x, y, tol=1e-6)`, `clamp(x, lo, hi)`, `same(a, b, *names)` (the named fields are equal; without names: each declared field of the group).

## Rules

- The function name is the id of the entry. The docstring quotes the words of Specs. Use an id that says what the predicate states, and keep it while Specs does not change there.
- A predicate returns `True`, `False` or `None`. `None` means: the predicate says nothing about this row. For a row outside the condition of the predicate, return `None`, not `True`. The tool then gives IDLE when no scenario reaches the condition.
- `fixes` names the fields whose value the predicate decides completely. A field that no predicate fixes is undecided. Do not name a field in `fixes` when the predicate only limits it.
- Say in a comment what a row of the group is: which instance, which moment.
- Write an order as "the value of which row", not as the steps of a program. "The system reads `exhausted` before it updates it" is: the predicate reads `a.exhausted`.
- Compare floats with `approx`.
- A predicate reads only its rows. No import of project code, no file, no clock, no random number.
- A refusal is a predicate too: `same(a, b)` when the row says that the action was refused.
- When a predicate needs a large value (a grid, an image), the probe evaluates it and the group has a boolean field for the result. The predicate of the IR is then `r.<field>`.

## Example

`Specs/stamina.vibe`:

````
The player has stamina. Running uses it. Walking or standing refills it.
At 0 stamina the player cannot run until stamina is back at 20%.
The UI shows stamina as a bar above the player's head.

```csharp
Stamina : Component {
    float current, max;   // max = 100 by default
    bool exhausted;       // true at 0, false again at 20% of max
}

// Saved in the save file. strict: exactly these fields, no more.
strict SavedStamina { float current; }

StaminaSystem : time O(players) // every tick
{
    if (player is running && !exhausted) current -= 15 * dt;
    else                                 current += 10 * dt;
    clamp current to 0..max;
    update exhausted;
}

StaminaBar { A UI bar that follows the player's head. Hidden when full. }

// TODO: food gives more max stamina
```
````

`Specs-vbc/ir/stamina.vibe.py`:

```python
"""IR of stamina.vibe"""
from vbc import spec, obs, always, step, human, bound, static, reading, approx, clamp

spec("stamina.vibe", "8d555c1580ff4fdd453cad5b9809a78f4af10534")

# One row per player per tick. A row holds the values at the end of the tick.
# `running`: the player ran in this tick.
stamina = obs("stamina", fields="current exhausted bar_visible", given="max dt running")
# One row per save.
saved = obs("saved_stamina", fields="fields")


@always(stamina)
def in_range(r):
    "clamp current to 0..max"
    return 0 <= r.current <= r.max


@step(stamina, fixes="current")
def drain_or_refill(a, b):
    "if (player is running && !exhausted) current -= 15 * dt; else current += 10 * dt; clamp"
    d = -15 * b.dt if (b.running and not a.exhausted) else 10 * b.dt
    return approx(b.current, clamp(a.current + d, 0, b.max))


@step(stamina, fixes="exhausted")
def exhausted_state(a, b):
    "exhausted: true at 0, false again at 20% of max"
    want = True if b.current == 0 else False if b.current >= 0.2 * b.max else a.exhausted
    return b.exhausted == want


@step(stamina)
def no_run_while_exhausted(a, b):
    "At 0 stamina the player cannot run until stamina is back at 20%."
    return (not b.running) if a.exhausted else None


@always(stamina, fixes="bar_visible")
def bar_hidden_when_full(r):
    "Hidden when full."
    return r.bar_visible == (r.current < r.max)


@always(saved, fixes="fields")
def saved_is_strict(r):
    "strict SavedStamina { float current; }"
    return sorted(r.fields) == ["current"]


human("bar_follows_head", "A UI bar that follows the player's head.")
bound("system_time", "StaminaSystem: time O(players) per tick")
static("max_default", "max = 100 by default")
reading("back_at_20", '"back at 20%" is: current >= 0.2 * max')
reading("order", "The system reads `exhausted` of the tick before, and updates `exhausted` last.")
```

What the example shows:

- `Stamina` is fuzzy: the IR has no predicate for its form. `SavedStamina` is `strict`: one predicate.
- `TODO: food` has no entry.
- `no_run_while_exhausted` returns `None` while the player is not exhausted. A scenario in which the player is never exhausted leaves it IDLE.
- The question that the IR cannot answer, and that Step 0 asks the owner as a scenario: "current = 5 and exhausted = true at the save. After the load, can the player run?" The save has only `current`, and `exhausted` between 0 and 20% does not follow from `current`.

A trace of two ticks and one save:

```
{"src":"stamina","key":"p0","t":0,"dt":0.1,"max":100,"running":true,"current":98.5,"exhausted":false,"bar_visible":true}
{"src":"stamina","key":"p0","t":1,"dt":0.1,"max":100,"running":true,"current":97.0,"exhausted":false,"bar_visible":true}
{"src":"world","t":1,"digest":"9f2c41"}
{"src":"saved_stamina","key":"p0","fields":["current"]}
```

The `world` row is baseline: the IR has no group with this name.
