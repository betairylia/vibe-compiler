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
