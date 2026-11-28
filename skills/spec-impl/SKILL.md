---
name: spec-impl
description: Change the code so it satisfies the owner's Specs. Writes the IR of the Specs changes, works on the delta since the synced commit, records traces before and after, validates one time, updates the Specs-vbc notes in the same commit. Stops without partial work when the spec has a problem. Use when the user types /spec-impl.
---

# /spec-impl

Read `WORKFLOW.md` of the `spec-align` skill first (`../spec-align/WORKFLOW.md` from the folder of this skill).

Goal: change the code so it satisfies `Specs/`. The run does not need `/spec-align` before it.

1. Do Step 0. On a failure, stop.
2. Read the notes of the spec files of the delta, then the code that the delta touches. The work list is: each predicate of the delta that the code does not satisfy, and each `Open` entry that the delta or the argument covers. Do not widen the work to related code. Write no notes yet. If stop point 2 applies, stop.
3. Before the first change: run the scenarios that reach the work list, and keep their traces as "before".
4. Implement with the rule "Optimize", and review the diff. Add the probes for the observation groups of the delta. Add a scenario when no scenario reaches a predicate of the work list. During the work, run only the scenarios of the work list. If a subagent writes the code, its brief names the predicates, the `strict` constructs, the bounds and the optimized forms to write.
5. Remove the code that this run made dead: no reference is left except its own tests. Remove those tests with it. Prove it first: search the code, the tests, the assets, the build files and access by name. If you cannot prove it, keep the code for step 8. Leave older dead code and name it in the report.
6. Validate one time, on the final state: the validation of the project, then `check` and `diff` on the traces after the change. Apply the section "Verdicts".
7. Update the notes: the `Mapping` and `Read` entries, an `Open` entry with its reason for each difference that the run could not close, and `synced_to` = Specs HEAD when each difference of the delta is closed or `Open`. Commit code and notes together.
8. If this run made code obsolete that is still referenced, ask the owner. Use one AskUserQuestion call with the list inside the question: the code, what refers to it, what its removal changes. Remove only what the owner approves, in a separate commit, and validate again only what the removal can affect.
9. Report: the commits, the differences closed, the verdict with the fields that changed by class, each `undecided` field as a scenario, the count of predicates CHECKED and READ, the `Open` entries with their reasons, the dead code removed, the optimizations seen outside the scope, the answers of step 8, the validation result, the problems of Step 0 outside the delta, the manual checks that stay with the owner (the `human` entries of the delta).

When the project gives no scenario command, skip step 3 and the tool in step 6, verify by reading, and say so in the report.

Argument: what the owner wants in this run. It directs the run and does not override `Specs/`: a conflict is a stop. With an empty delta, do the part that the argument names; without an argument, report that the code is in sync and list the `Open` entries.

Runs without a delta that the argument can ask for (section "Verdicts" gives what each can end with):

- `optimize <part>` or `restructure <part>`: change the code of the part, inside the rule "Optimize". The verdict must be SAME.
- `rewrite <part>`: write the part again from Specs and the IR, not from the old code. CHANGED is permitted inside the part.
- `probes <part>`: add probes and scenarios for the part, and no other change. `diff` must show no difference in the baseline.
