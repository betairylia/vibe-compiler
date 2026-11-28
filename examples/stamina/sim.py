#!/usr/bin/env python3
"""A toy implementation of stamina.vibe that records a trace.

  python sim.py > trace.jsonl
  python sim.py --bug clear10    exhausted ends at 10% (a predicate fails)
  python sim.py --bug runs       the player runs while exhausted (a predicate fails)
  python sim.py --bug saveall    the save has one more field (a predicate fails)
  python sim.py --variant b      other behaviour that the spec does not give (no predicate fails)
"""
import argparse
import json

ap = argparse.ArgumentParser()
ap.add_argument("--bug", default="")
ap.add_argument("--variant", default="a")
a = ap.parse_args()

dt, mx = 0.1, 100.0
current, exhausted, steps = mx, False, 0
# The script of the scenario: (ticks, the player wants to run)
script = [(5, False), (80, True), (25, False), (10, True), (120, False)]
t = 0
for ticks, wants_run in script:
    for _ in range(ticks):
        running = wants_run and (a.bug == "runs" or not exhausted)
        current += -15 * dt if (running and not exhausted) else 10 * dt
        current = max(0.0, min(mx, current))
        back = 0.1 if a.bug == "clear10" else 0.2
        exhausted = True if current == 0 else False if current >= back * mx else exhausted
        steps += 1 if running else (2 if a.variant == "b" else 0)
        print(json.dumps({"src": "stamina", "key": "p0", "t": t, "dt": dt, "max": mx,
                          "running": running, "current": round(current, 6),
                          "exhausted": exhausted, "bar_visible": current < mx}))
        # Baseline: a value that the spec does not mention.
        print(json.dumps({"src": "world", "t": t, "footsteps": steps}))
        t += 1
fields = ["current", "exhausted"] if a.bug == "saveall" else ["current"]
print(json.dumps({"src": "saved_stamina", "key": "p0", "fields": fields}))
