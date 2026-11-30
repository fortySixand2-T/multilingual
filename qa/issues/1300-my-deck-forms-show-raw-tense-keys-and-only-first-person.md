---
id: 1300
title: My deck "Forms" list shows raw key "pretérito_indefinido" and only the "yo" form
severity: low
area: web
persona: absolute-beginner
status: done
found: 2026-11-30
---

## Steps to reproduce
1. Sign in (Spanish app, A1), open My deck.
2. Look up "madrugar", press "Add to my deck".
3. On the new card press "Forms & examples". "Loading forms…" shows for ~30 s.

## Expected
Readable tense names ("pretérito indefinido") with a clear label column; ideally the full present table that course verbs get (Present tense, yo/tú/él...).

## Actual
FORMS shows four rows: "presente / yo madrugo", "pretérito_indefinido / yo madrugué", "futuro / yo madrugaré", "imperfecto / yo madrugaba". The underscore key is shown raw and the label column is too narrow (label touches the value). Only the "yo" form of each tense is given, so a learner cannot see how the verb changes by person. "Loading forms…" gives no progress for ~30 s.

## Notes
Course verb decks (/vocab/a1/verbs/irregular) render a clean 6-row Present tense table, so this is inconsistent.

## Triage
- Explanation: Labels shown raw because forms output is unnormalised for Spanish (same cause as 1260); 'yo'-only forms are by prompt design (4 entries, 1st person) and the ~30 s load is 7B latency, not a defect.
- Against spec: Spec: forms are a compact reference, not a full table.
- Verdict: validated
- Rationale: Narrowed to label formatting (underscore -> space, column width); fixed together with 1260. Full-person table and latency: not actioned.

## Critic
- Challenge: Light pass: low impact, consider no change.
- Holds up? Yes; PM triage is consistent with the code and spec. 1303 not independently reproduced, so fix should be a minimal inline hint only.
- Final verdict: validated

Fix: d67fa34 + ee813ac: readable labels via tidy_forms; wider label column in web/src/screens/WordDetail.tsx.
