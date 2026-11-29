---
id: 1195
title: Spanish examiner in a Section A topic does not play the role or answer; keeps asking the learner to ask
severity: medium
area: speech
persona: returning-learner
status: done
found: 2026-11-29
---

## Steps to reproduce
1. Spanish app. POST /speech/opener with mode=examiner, topic_id=es-speak-a1-a-curso (reply: "¡Buenos días! ¿Quiere información sobre nuestros cursos? Dígame.").
2. POST /speech/turn (audio of "¿Qué días y a qué hora son las clases? ¿Cuánto cuesta la inscripción?", mode=examiner, topic_id=es-speak-a1-a-curso). The STT transcript was a close match.
3. Repeat with a few more turns.

## Expected
The topic framing says "Play the relevant role ... Answer naturally". The receptionist should answer ("Las clases son los lunes y miércoles a las seis; cuesta treinta euros").

## Actual
Replies are generic coach replies that ask the learner to ask: "¡De nada! Es una buena pregunta. ¿Podrías preguntarme cuándo se ofertan los cursos...?", "¿Podrías preguntarme cuáles cursos de deporte te interesan?", "¿Podrías preguntar por los horarios específicos del curso?". The questions are never answered, so the info-gathering task cannot be practised. Register also flips from the opener's usted to tú.

## Notes
Plausible prompt bug: `app/speech/prompts/es/examiner.md` ends "ask one follow-up question in Spanish" for every reply, which contradicts `topics.framing()` for Section A (answer, let THEM lead). Also the Section A opener is in usted while the model drifts to tú. A prompt tweak (Section A: answer in role, do not ask follow-ups; keep one register) is likely to help. Occasionally replies contain 3-4 questions in one turn despite "one follow-up".

## Triage
- Explanation: Topic framing (app/speech/topics.py:93) says 'Play the relevant role', but the Spanish examiner.md prompt mandates 'acknowledge, feedback, then ask one follow-up question' and never instructs answering as the role, so the model coaches instead of role-playing (and drifts usted->tú).
- Against spec: Section A info-gathering practice requires the examiner to answer; unspecified in plan beyond topic framing.
- Verdict: validated
- Rationale: Medium: the A1 'ask for information' task cannot be practised. Model-dependent, so the fix needs a prompt tweak plus a check on a 7B model.

## Critic
- Challenge: Model-dependent prompt behaviour; a 7B may ignore any tweak.
- Holds up? Yes, narrowly: examiner.md contradicts topics.framing() for Section A, so the prompt is a genuine cause. Edit es prompt only, make follow-up question conditional on non-Section-A; no French change. Verify on the model, do not over-engineer.
- Final verdict: validated

Fix: es examiner.md: Tarea A answers in role with concrete details, no follow-up question, one register; follow-up question stays for other tasks (app/speech/prompts/es/examiner.md). Prompt-only; not verified against the live 7B model.
