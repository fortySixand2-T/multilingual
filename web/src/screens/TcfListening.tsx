import { useEffect, useRef, useState } from "react";
import { api, CompSetView, ExamGraded, ExamSection, fetchAudioUrl } from "../api";

// The TCF listening test, taken as on exam day: one recording per question, heard
// once and started for you; the question is spoken at the end of the recording, so
// only the four choices are on screen; no going back; one clock for the whole test.
// Answers are graded by the server when the test ends (or the clock runs out).
const LETTERS = "ABCD";

type Phase = "intro" | "running" | "submitting" | "review";

export default function TcfListening({
  attemptId,
  section,
  recorded,
  onGraded,
}: {
  attemptId: number;
  section: ExamSection;
  recorded: boolean;
  onGraded: () => void;
}) {
  const ids = section.comprehension_set_ids ?? [];
  const [phase, setPhase] = useState<Phase>("intro");
  const [items, setItems] = useState<CompSetView[]>([]);
  const [index, setIndex] = useState(0);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [audio, setAudio] = useState<"loading" | "playing" | "ended" | "blocked">("loading");
  const [deadline, setDeadline] = useState(0);
  const [now, setNow] = useState(Date.now());
  const [graded, setGraded] = useState<ExamGraded | null>(null);
  const [error, setError] = useState("");
  const player = useRef<HTMLAudioElement | null>(null);
  const answersRef = useRef(answers);
  answersRef.current = answers;

  const stopAudio = () => {
    player.current?.pause();
    player.current = null;
  };
  useEffect(() => stopAudio, []);

  const start = async () => {
    setError("");
    try {
      setItems(await Promise.all(ids.map((id) => api.comprehensionSet(id))));
      setNow(Date.now()); // else the clock starts from when this screen opened
      setDeadline(Date.now() + section.time_limit_seconds * 1000);
      setIndex(0);
      setPhase("running");
    } catch (e: any) {
      setError(e.message);
    }
  };

  const submit = async () => {
    stopAudio();
    setPhase("submitting");
    try {
      const r = await api.examAnswers(attemptId, section.skill, answersRef.current);
      setGraded(r);
      setPhase("review");
      onGraded();
    } catch (e: any) {
      setError(e.message);
      setPhase("running");
    }
  };

  // Each recording plays once, by itself, when its question opens.
  useEffect(() => {
    if (phase !== "running" || !items[index]?.audio_url) return;
    let cancelled = false;
    setAudio("loading");
    fetchAudioUrl(items[index].audio_url!)
      .then((url) => {
        if (cancelled) return;
        const a = new Audio(url);
        a.onended = () => setAudio("ended");
        player.current = a;
        return a.play().then(
          () => setAudio("playing"),
          () => setAudio("blocked"), // autoplay refused: one tap starts it, still only once
        );
      })
      .catch(() => !cancelled && setAudio("ended"));
    return () => {
      cancelled = true;
      stopAudio();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase, index, items]);

  // One clock for the whole test; at zero the answers given so far are handed in.
  useEffect(() => {
    if (phase !== "running") return;
    const t = setInterval(() => setNow(Date.now()), 500);
    return () => clearInterval(t);
  }, [phase]);
  const left = Math.max(0, Math.ceil((deadline - now) / 1000));
  useEffect(() => {
    if (phase === "running" && left === 0) void submit();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [left, phase]);

  if (phase === "review" && graded) return <Review graded={graded} />;

  if (phase === "intro") {
    return (
      <div className="card">
        <strong>Listening · {ids.length} questions · {Math.round(section.time_limit_seconds / 60)} min</strong>
        {recorded ? (
          <p className="muted">✓ Recorded.</p>
        ) : (
          <>
            <ul className="muted" style={{ margin: "10px 0", paddingLeft: 20, lineHeight: 1.6 }}>
              <li>One recording per question, from easy (A1) to hard (C2).</li>
              <li>Each recording plays <strong>once</strong>, by itself. The question is spoken at the end.</li>
              <li>Pick one of the four answers on screen, then go on once the recording ends. You can't go back.</li>
              <li>The clock runs for the whole test; at zero your answers are handed in.</li>
            </ul>
            <button className="btn" onClick={start}>Start the listening test</button>
          </>
        )}
        {error && <div className="feedback no" style={{ marginTop: 12 }}>{error}</div>}
      </div>
    );
  }

  const item = items[index];
  const q = item.questions[0];
  const last = index === items.length - 1;
  const mm = String(Math.floor(left / 60)).padStart(2, "0");
  const ss = String(left % 60).padStart(2, "0");
  return (
    <div className="card stack">
      <div className="btn-row" style={{ justifyContent: "space-between" }}>
        <strong>Question {index + 1} / {items.length}</strong>
        <span className="pill" aria-label="time left" style={{ color: left < 60 ? "var(--coral)" : undefined }}>
          ⏱ {mm}:{ss}
        </span>
      </div>
      <div className="muted" aria-live="polite">
        {audio === "loading" && "Loading the recording…"}
        {audio === "playing" && "🔊 Listen…"}
        {audio === "ended" && "Choose your answer."}
        {audio === "blocked" && (
          <button
            className="btn secondary"
            onClick={() => player.current?.play().then(() => setAudio("playing"), () => setAudio("ended"))}
          >
            ▶ Play the recording
          </button>
        )}
      </div>
      <div className="options" role="radiogroup" aria-label={`Question ${index + 1}`}>
        {q.options.map((o, i) => (
          <button
            key={o}
            role="radio"
            aria-checked={answers[q.id] === o}
            className={`option${answers[q.id] === o ? " selected" : ""}`}
            onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: o }))}
          >
            <strong>{LETTERS[i]}.</strong> {o}
          </button>
        ))}
      </div>
      <button
        className="btn wide"
        disabled={phase === "submitting" || audio !== "ended"} // no skipping a recording
        onClick={() => (last ? void submit() : setIndex(index + 1))}
      >
        {last ? "Finish the test" : "Next question"}
      </button>
      {error && <div className="feedback no">{error}</div>}
    </div>
  );
}

function Review({ graded }: { graded: ExamGraded }) {
  return (
    <div className="card stack">
      <div className="center">
        <div style={{ fontSize: 34, fontWeight: 800 }}>{graded.score} / 699</div>
        <div className="muted">
          {graded.correct} / {graded.total} correct · NCLC {graded.clb} (estimate)
        </div>
      </div>
      {graded.results.map((r, i) => (
        <details key={r.question_id} className={`option ${r.correct ? "correct" : "wrong"}`}>
          <summary>
            <strong>{i + 1}.</strong> {r.correct ? "✓" : "✗"} {r.prompt}
          </summary>
          <div style={{ marginTop: 8 }}>
            {!r.correct && <div>Your answer: {r.your_answer ?? "— (no answer)"}</div>}
            <div>Answer: <strong>{r.correct_answer}</strong></div>
            {r.explain && <div className="muted">{r.explain}</div>}
            {r.script && (
              <pre className="muted" style={{ whiteSpace: "pre-wrap", fontFamily: "inherit", marginTop: 8 }}>
                {r.script}
              </pre>
            )}
          </div>
        </details>
      ))}
    </div>
  );
}
