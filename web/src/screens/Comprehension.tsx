import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, CompSetSummary } from "../api";
import { useLevel } from "../level";
import { useLanguage } from "../language";

export default function Comprehension() {
  const { ui } = useLanguage();
  const nav = useNavigate();
  const { level } = useLevel();
  const [sets, setSets] = useState<CompSetSummary[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    setSets(null);
    setError("");
    api.comprehensionSets(level).then((r) => setSets(r.sets)).catch((e) => setError(e.message));
  }, [level]);

  if (error) return <div className="card center">Couldn't load comprehension: {error}</div>;
  if (!sets) return <div className="muted">Loading…</div>;

  // TCF sets (short documents on one topic, four choices) are their own group.
  const groups: { skill: "reading" | "listening"; exam: "tef" | "tcf"; label: string; icon: string }[] = [
    { skill: "reading", exam: "tef", label: "Reading", icon: "📖" },
    { skill: "reading", exam: "tcf", label: `${ui.topic_sets} reading`, icon: "📝" },
    { skill: "listening", exam: "tef", label: "Listening", icon: "🎧" },
  ];

  return (
    <div>
      <h1>Read &amp; Listen</h1>
      <p className="muted" style={{ marginTop: -10 }}>Timed comprehension sets — graded with explanations.</p>

      {groups.map((g) => {
        const items = sets.filter((s) => s.skill === g.skill && (s.exam ?? "tef") === g.exam);
        if (items.length === 0) return null;
        return (
          <div className="unit" key={g.label}>
            <div className="unit-head">
              <div className="unit-icon">{g.icon}</div>
              <div className="unit-title">{g.label}</div>
            </div>
            {items.map((s) => (
              <button key={s.id} className="lesson-node" onClick={() => nav(`/comprehension/${s.id}`)}>
                <span className="node-dot available">{g.icon}</span>
                <span className="grow">
                  <div className="node-title">{s.title}</div>
                  <div className="node-sub">
                    {s.topic && <span style={{ textTransform: "capitalize" }}>{s.topic} · </span>}
                    {s.questions} questions
                    {s.time_limit_seconds ? ` · ${s.time_limit_seconds}s` : ""}
                    {s.accent ? ` · ${s.accent.toUpperCase()} accent` : ""}
                    {!s.allow_replay ? " · no replay" : ""}
                  </div>
                </span>
              </button>
            ))}
          </div>
        );
      })}
    </div>
  );
}
