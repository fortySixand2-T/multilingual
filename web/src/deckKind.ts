import type { VocabCard } from "./api";

// Which word-type deck a card belongs to. Nouns are studied by theme; pronominal verbs
// (se lever, s'inscrire) get their own deck instead of regular / irregular.
export type DeckKind = "noun" | "adjective" | "regular" | "irregular" | "pronominal" | "other";

export const KIND_LABELS: Record<Exclude<DeckKind, "noun">, string> = {
  adjective: "adjectives",
  regular: "regular verbs",
  irregular: "irregular verbs",
  pronominal: "pronominal verbs",
  other: "other words",
};

export function deckKind(c: VocabCard): DeckKind {
  if (c.verb_group) return /^(se |s')/.test(c.fr) ? "pronominal" : (c.verb_group as DeckKind);
  if (c.pos === "noun" || c.pos === "adjective") return c.pos;
  return "other";
}
