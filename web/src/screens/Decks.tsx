import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, VocabCard } from "../api";
import { deckKind, inDeck, KIND_LABELS, KindDeck } from "../deckKind";

// Vocabulary across every level. Each level has an "All words" deck, its nouns by
// theme, then adjectives, regular / irregular / pronominal verbs (each card with its
// present tense), verbs + preposition (essayer de, demander qqch à qqn) and other
// words. The TCF topic decks (words picked from each TCF
// reading set) follow.
const KINDS = Object.keys(KIND_LABELS) as KindDeck[];

function Tile({ to, title, count, dashed }: { to: string; title: string; count: number; dashed?: boolean }) {
  return (
    <Link
      to={to}
      className="card"
      style={{ flex: "1 1 140px", textDecoration: "none", borderStyle: dashed ? "dashed" : undefined }}
    >
      <div style={{ fontWeight: 700, textTransform: "capitalize" }}>{title}</div>
      <div className="muted" style={{ fontSize: 13 }}>{count} cards</div>
    </Link>
  );
}

const row = { display: "flex", flexWrap: "wrap", gap: 12, marginBottom: 12 } as const;
const subhead = { margin: "8px 0 6px", fontSize: 14 } as const;

export default function Decks() {
  const [cards, setCards] = useState<VocabCard[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.vocab().then((r) => setCards(r.cards)).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="card center">Couldn't load vocabulary: {error}</div>;
  if (!cards) return <div className="muted">Loading…</div>;

  const count = (m: Map<string, number>, key: string) => m.set(key, (m.get(key) ?? 0) + 1);
  // level -> its cards, preserving the order levels first appear
  const levels = new Map<string, VocabCard[]>();
  for (const c of cards) levels.set(c.level ?? "?", [...(levels.get(c.level ?? "?") ?? []), c]);
  // "level/topic" -> word count, for each TCF reading set's deck
  const tcf = new Map<string, number>();
  for (const c of cards) for (const d of c.tcf_decks ?? []) count(tcf, `${d.level}/${d.topic}`);

  return (
    <div>
      <h2 style={{ marginBottom: 4 }}>Vocabulary</h2>
      <p className="muted" style={{ marginTop: 0 }}>
        Flip through a deck to memorize — {cards.length} words across {levels.size} levels. Flip a
        verb for its present tense.
      </p>

      {[...levels].map(([level, words]) => {
        const kinds = new Map(KINDS.map((k) => [k, words.filter((c) => inDeck(c, k)).length]));
        const themes = new Map<string, number>();
        for (const c of words) if (deckKind(c) === "noun") for (const t of c.tags ?? []) count(themes, t);
        return (
          <section key={level} style={{ marginTop: 20 }}>
            <h3 style={{ textTransform: "uppercase", margin: "0 0 8px" }}>{level}</h3>
            <div style={row}>
              <Tile to={`/vocab/${level}/all`} title="★ All words" count={words.length} dashed />
            </div>
            <h4 style={subhead}>Nouns by theme</h4>
            <div style={row}>
              {[...themes].sort((a, b) => a[0].localeCompare(b[0])).map(([tag, n]) => (
                <Tile key={tag} to={`/vocab/${level}/${encodeURIComponent(tag)}`} title={tag} count={n} />
              ))}
            </div>
            <h4 style={subhead}>Adjectives, verbs and other words</h4>
            <div style={row}>
              {KINDS.filter((k) => kinds.get(k)).map((k) => (
                <Tile key={k} to={`/vocab/${level}/kind/${k}`} title={KIND_LABELS[k]} count={kinds.get(k)!} />
              ))}
            </div>
          </section>
        );
      })}

      {tcf.size > 0 && (
        <section style={{ marginTop: 20 }}>
          <h3 style={{ margin: "0 0 4px" }}>TCF topics</h3>
          <p className="muted" style={{ marginTop: 0, fontSize: 14 }}>
            The key words of each TCF reading set — learn them before or after you read.
          </p>
          <div style={row}>
            {[...tcf].sort((a, b) => a[0].localeCompare(b[0])).map(([key, n]) => {
              const [level, topic] = key.split("/");
              return (
                <Tile
                  key={key}
                  to={`/vocab/${level}/tcf/${encodeURIComponent(topic)}`}
                  title={`${level.toUpperCase()} · ${topic}`}
                  count={n}
                />
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
