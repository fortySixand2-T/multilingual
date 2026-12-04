import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import Decks from "./Decks";
import { api } from "../api";

vi.mock("../api", () => ({ api: { vocab: vi.fn() } }));

describe("Vocabulary decks", () => {
  it("shows one TCF topic deck per reading set, counting its words across levels", async () => {
    const sante = [{ level: "b1", topic: "santé" }];
    vi.mocked(api.vocab).mockResolvedValue({
      cards: [
        { id: "pharmacie", fr: "pharmacie", en: "pharmacy", level: "a2", tags: ["sante"], tcf_decks: sante },
        { id: "vaccination", fr: "vaccination", en: "vaccination", level: "b1", tags: ["health"], tcf_decks: sante },
        { id: "chien", fr: "chien", en: "dog", level: "a1", tags: ["animals"] },
      ],
    } as never);
    render(
      <MemoryRouter>
        <Decks />
      </MemoryRouter>,
    );

    expect(await screen.findByText("TCF topics")).toBeInTheDocument();
    const tile = screen.getByText("B1 · santé").closest("a") as HTMLAnchorElement;
    expect(tile).toHaveAttribute("href", `/vocab/b1/tcf/${encodeURIComponent("santé")}`);
    expect(tile).toHaveTextContent("2 cards");
  });

  it("groups each level into nouns by theme, then adjectives, verbs and other words", async () => {
    vi.mocked(api.vocab).mockResolvedValue({
      cards: [
        { id: "maison", fr: "maison", en: "house", level: "a2", pos: "noun", tags: ["house"] },
        { id: "grand", fr: "grand", en: "big", level: "a2", pos: "adjective", tags: ["house"] },
        {
          id: "habiter",
          fr: "habiter",
          en: "to live",
          level: "a2",
          pos: "verb",
          verb_group: "regular",
          tags: ["house"],
          patterns: [{ fr: "habiter à + ville", en: "to live in", ex: "J'habite à Laval.", ex_en: "I live in Laval." }],
        },
        { id: "se_lever", fr: "se lever", en: "to get up", level: "a2", pos: "verb", verb_group: "regular", tags: ["routine"] },
        { id: "souvent", fr: "souvent", en: "often", level: "a2", pos: "adverb", tags: ["time"] },
      ],
    } as never);
    render(
      <MemoryRouter>
        <Decks />
      </MemoryRouter>,
    );

    const tile = async (name: string) => (await screen.findByText(name)).closest("a") as HTMLAnchorElement;
    expect(await tile("house")).toHaveTextContent("1 cards"); // the noun only
    expect(screen.queryByText("routine")).not.toBeInTheDocument(); // no nouns in it
    expect(await tile("adjectives")).toHaveAttribute("href", "/vocab/a2/kind/adjective");
    expect(await tile("regular verbs")).toHaveTextContent("1 cards");
    expect(await tile("pronominal verbs")).toHaveAttribute("href", "/vocab/a2/kind/pronominal");
    expect(await tile("other words")).toHaveTextContent("1 cards");
    expect(await tile("verbs + preposition")).toHaveAttribute("href", "/vocab/a2/kind/preposition");
    expect(screen.queryByText("irregular verbs")).not.toBeInTheDocument(); // none at this level
    expect(await tile("★ All words")).toHaveTextContent("5 cards");
  });
});
