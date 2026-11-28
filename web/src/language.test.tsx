import { describe, it, expect, vi, beforeEach } from "vitest";
import { act, render, screen } from "@testing-library/react";
import { FRENCH, LanguageProvider, useLanguage } from "./language";
import MyDeck from "./screens/MyDeck";
import { api } from "./api";

vi.mock("./api", () => ({
  api: { health: vi.fn(), myDeck: vi.fn() },
  fetchAudioUrl: vi.fn(),
}));

const SPANISH = {
  code: "es",
  name: "Spanish",
  locale: "es-ES",
  ui: {
    lookup_example: "e.g. madrugada",
    type_here: "escribe aquí…",
    translate_here: "traduce…",
    answer_here: "Escribe tu respuesta aquí…",
  },
};

function Probe() {
  const { name, locale } = useLanguage();
  return <div data-testid="lang">{`${name} ${locale}`}</div>;
}

const renderWith = (health: Promise<unknown>) => {
  vi.mocked(api.health).mockReturnValue(health as never);
  return render(
    <LanguageProvider>
      <Probe />
      <MyDeck />
    </LanguageProvider>,
  );
};

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.myDeck).mockResolvedValue({ cards: [] });
});

describe("language pack", () => {
  it("a Spanish /health payload switches the labels, placeholders and locale", async () => {
    renderWith(Promise.resolve({ language: SPANISH }));
    expect(await screen.findByText("Spanish es-ES")).toBeTruthy();
    expect(screen.getByText(/Your own Spanish words/)).toBeTruthy();
    expect(screen.getByPlaceholderText("e.g. madrugada")).toBeTruthy();
    expect(screen.queryByText(/French/)).toBeNull();
  });

  it("French is the default before /health answers, so nothing flickers", () => {
    renderWith(new Promise(() => {}));
    expect(screen.getByTestId("lang").textContent).toBe("French fr-CA");
    expect(screen.getByText(/Your own French words/)).toBeTruthy();
    expect(screen.getByPlaceholderText(FRENCH.ui.lookup_example)).toBeTruthy();
  });

  it.each([
    ["predates language packs", () => Promise.resolve({ status: "ok" })],
    ["fails", () => Promise.reject(new Error("down"))],
  ])("stays French when /health %s", async (_, health) => {
    renderWith(health());
    await act(async () => {}); // let the fetch settle
    expect(screen.getByTestId("lang").textContent).toBe("French fr-CA");
    expect(screen.getByText(/Your own French words/)).toBeTruthy();
  });

  it("screens rendered without a provider read French", () => {
    render(<Probe />);
    expect(screen.getByTestId("lang").textContent).toBe("French fr-CA");
  });
});
