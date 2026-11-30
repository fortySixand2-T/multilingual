import { describe, it, expect, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import Credits from "./Credits";
import { FRENCH, useLanguage } from "./language";

vi.mock("./language", async (orig) => ({ ...(await orig<object>()), useLanguage: vi.fn() }));

describe("Credits", () => {
  it("credits Wiktionary and Lexique, says they were adapted, and links the licence", () => {
    vi.mocked(useLanguage).mockReturnValue(FRENCH);
    render(<Credits />);
    expect(screen.getByRole("link", { name: "Wiktionary" })).toHaveAttribute("href", "https://en.wiktionary.org");
    expect(screen.getByRole("link", { name: "Lexique 3" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "CC BY-SA 4.0" })).toHaveAttribute(
      "href",
      "https://creativecommons.org/licenses/by-sa/4.0/",
    );
    expect(screen.getByText(/adapted and shortened/)).toBeInTheDocument();
  });

  it("credits the Spanish pack's wordfreq, not Lexique (QA 1251)", () => {
    vi.mocked(useLanguage).mockReturnValue({
      ...FRENCH,
      code: "es",
      lexicon_credit: { what: "word frequency", name: "wordfreq", url: "https://github.com/rspeer/wordfreq" },
    });
    render(<Credits />);
    expect(screen.getByRole("link", { name: "Wiktionary" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "wordfreq" })).toHaveAttribute("href", "https://github.com/rspeer/wordfreq");
    expect(screen.queryByRole("link", { name: "Lexique 3" })).toBeNull();
    expect(screen.getByText(/word frequency from/)).toBeInTheDocument();
  });

  it("does not credit the French-only Lexique where the pack has no lexicon", () => {
    vi.mocked(useLanguage).mockReturnValue({ ...FRENCH, has_lexicon: false });
    render(<Credits />);
    expect(screen.getByRole("link", { name: "Wiktionary" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Lexique 3" })).toBeNull();
    expect(screen.getByRole("link", { name: "CC BY-SA 4.0" })).toBeInTheDocument();
  });
});
