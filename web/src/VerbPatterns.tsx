import type { VerbPattern } from "./api";

// A verb's constructions on the back of its card: each pattern, its meaning and an
// example. Authored and checked (content/<lvl>/verb_patterns.yaml), never generated.
export default function VerbPatterns({ patterns }: { patterns: VerbPattern[] }) {
  return (
    <ul className="verb-patterns" style={{ listStyle: "none", padding: 0, margin: 0, textAlign: "left" }}>
      {patterns.map((p) => (
        <li key={p.fr} style={{ marginBottom: 8 }}>
          <strong>{p.fr}</strong> — {p.en}
          <div style={{ fontStyle: "italic" }}>{p.ex}</div>
          <div className="muted" style={{ fontSize: 13 }}>{p.ex_en}</div>
        </li>
      ))}
    </ul>
  );
}
