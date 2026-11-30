import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, VocabCard } from "../api";
import { useLanguage } from "../language";

// Vocabulary across every level: verb decks first (regular / irregular per level,
// each card with its present tense), TCF topic decks (words picked from each TCF
// reading set), then themed decks (by tag, without the verbs), with an "All words"
// deck per level for one big study session.
export default function Decks() {
  const { ui } = useLanguage();
  const [cards, setCards] = useState<VocabCard[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.vocab().then((r) => setCards(r.cards)).catch((e) => setError(e.message));
  }, []);

  if (error) return <div className="card center">Couldn't load vocabulary: {error}</div>;
  if (!cards) return <div className="muted">Loading…</div>;

  // level -> { total, tag -> count }, preserving the order levels first appear
  const levels: { level: string; total: number; tags: [string, number][] }[] = [];
  for (const c of cards) {
    const lvl = c.level ?? "?";
    let entry = levels.find((l) => l.level === lvl);
    if (!entry) {
      entry = { level: lvl, total: 0, tags: [] };
      levels.push(entry);
    }
    entry.total += 1;
    if (c.verb_group) continue; // verbs live in the Verbs decks, not in the themes
    for (const t of c.tags ?? []) {
      const tc = entry.tags.find((x) => x[0] === t);
      if (tc) tc[1] += 1;
      else entry.tags.push([t, 1]);
    }
  }
  for (const l of levels) l.tags.sort((a, b) => a[0].localeCompare(b[0]));
  const verbs = (level: string, group: string) =>
    cards.filter((c) => c.level === level && c.verb_group === group).length;
  // "level/topic" -> word count, for each TCF reading set's deck
  const tcf = new Map<string, number>();
  for (const c of cards)
    for (const d of c.tcf_decks ?? []) tcf.set(`${d.level}/${d.topic}`, (tcf.get(`${d.level}/${d.topic}`) ?? 0) + 1);
  const tcfDecks = [...tcf].sort((a, b) => a[0].localeCompare(b[0]));

  return (
    <div>
      <h2 style={{ marginBottom: 4 }}>Vocabulary</h2>
      <p className="muted" style={{ marginTop: 0 }}>
        Flip through a theme to memorize — {cards.length} words across {levels.length} levels.
      </p>

      {/* No verb data (a pack without a lexicon) means empty decks: hide the section. */}
      {cards.some((c) => c.verb_group) && (
      <section style={{ marginTop: 20 }}>
        <h3 style={{ margin: "0 0 4px" }}>Verbs</h3>
        <p className="muted" style={{ marginTop: 0, fontSize: 14 }}>
          Regular and irregular verbs by level — flip a card for its present tense.
        </p>
        {levels.map(({ level }) => (
          <div key={level} style={{ display: "flex", flexWrap: "wrap", gap: 12, marginBottom: 12 }}>
            {(["regular", "irregular"] as const).map((group) => (
              <Link
                key={group}
                to={`/vocab/${level}/verbs/${group}`}
                className="card"
                style={{ flex: "1 1 140px", textDecoration: "none" }}
              >
                <div style={{ fontWeight: 700 }}>
                  <span style={{ textTransform: "uppercase" }}>{level}</span> · {group} verbs
                </div>
                <div className="muted" style={{ fontSize: 13 }}>{verbs(level, group)} cards</div>
              </Link>
            ))}
          </div>
        ))}
      </section>
      )}

      {tcfDecks.length > 0 && (
        <section style={{ marginTop: 20 }}>
          <h3 style={{ margin: "0 0 4px" }}>{ui.topic_sets} topics</h3>
          <p className="muted" style={{ marginTop: 0, fontSize: 14 }}>
            The key words of each {ui.topic_sets} reading set — learn them before or after you read.
          </p>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
            {tcfDecks.map(([key, count]) => {
              const [level, topic] = key.split("/");
              return (
                <Link
                  key={key}
                  to={`/vocab/${level}/tcf/${encodeURIComponent(topic)}`}
                  className="card"
                  style={{ flex: "1 1 140px", textDecoration: "none" }}
                >
                  <div style={{ fontWeight: 700 }}>
                    <span style={{ textTransform: "uppercase" }}>{level}</span> ·{" "}
                    <span style={{ textTransform: "capitalize" }}>{topic}</span>
                  </div>
                  <div className="muted" style={{ fontSize: 13 }}>{count} cards</div>
                </Link>
              );
            })}
          </div>
        </section>
      )}

      {levels.map(({ level, total, tags }) => (
        <section key={level} style={{ marginTop: 20 }}>
          <h3 style={{ textTransform: "uppercase", margin: "0 0 8px" }}>{level}</h3>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 12 }}>
            <Link
              to={`/vocab/${level}/all`}
              className="card"
              style={{ flex: "1 1 140px", textDecoration: "none", borderStyle: "dashed" }}
            >
              <div style={{ fontWeight: 700 }}>★ All words</div>
              <div className="muted" style={{ fontSize: 13 }}>{total} cards</div>
            </Link>
            {tags.map(([tag, count]) => (
              <Link
                key={tag}
                to={`/vocab/${level}/${encodeURIComponent(tag)}`}
                className="card"
                style={{ flex: "1 1 140px", textDecoration: "none" }}
              >
                <div style={{ fontWeight: 700, textTransform: "capitalize" }}>{tag}</div>
                <div className="muted" style={{ fontSize: 13 }}>{count} cards</div>
              </Link>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
