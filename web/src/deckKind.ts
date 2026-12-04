import type { VocabCard } from "./api";

// Which word-type deck a card belongs to. Nouns are studied by theme; pronominal verbs
// (se lever, s'inscrire) get their own deck instead of regular / irregular.
export type DeckKind = "noun" | "adjective" | "regular" | "irregular" | "pronominal" | "other";

// The word-type decks of a level, in order. "preposition" overlaps the verb decks: it
// drills how each verb links to what follows (essayer de, demander qqch à qqn).
export const KIND_LABELS = {
  adjective: "adjectives",
  regular: "regular verbs",
  irregular: "irregular verbs",
  pronominal: "pronominal verbs",
  preposition: "verbs + preposition",
  other: "other words",
} as const;
export type KindDeck = keyof typeof KIND_LABELS;

export function deckKind(c: VocabCard): DeckKind {
  if (c.verb_group) return /^(se |s')/.test(c.fr) ? "pronominal" : (c.verb_group as DeckKind);
  if (c.pos === "noun" || c.pos === "adjective") return c.pos;
  return "other";
}

// a verb with authored patterns, or whose headword carries its preposition (renoncer à)
const takesPreposition = (c: VocabCard) =>
  c.pos === "verb" && (!!c.patterns?.length || /\s(à|de)$/.test(c.fr));

export const inDeck = (c: VocabCard, kind: string) =>
  kind === "preposition" ? takesPreposition(c) : deckKind(c) === kind;
