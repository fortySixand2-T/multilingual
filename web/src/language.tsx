import { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { api, Language } from "./api";

// The language this deployment teaches (the server's language pack, from /health).
// French is the default until the fetch resolves — and if it fails — so the French
// app renders exactly as it did before packs existed. Screens read labels from here
// instead of hardcoding a language; never branch on `code`.

export const FRENCH: Language = {
  code: "fr",
  name: "French",
  locale: "fr-CA",
  ui: {
    brand: "TEF Prep",
    brand_mark: "🍁",
    lookup_example: "e.g. épanouissement",
    type_here: "écrivez ici…",
    translate_here: "traduisez…",
    answer_here: "Écrivez votre réponse ici…",
    exam: "TEF",
    scale: "CLB",
    estimate: "CLB estimate",
    goal_label: "target: CLB 7 (≈ B2)",
    topic_sets: "TCF",
  },
  has_lexicon: true,
  lexicon_credit: { what: "word gender and frequency", name: "Lexique 3", url: "http://www.lexique.org" },
};

const Ctx = createContext<Language>(FRENCH);

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [language, setLanguage] = useState<Language>(FRENCH);

  useEffect(() => {
    let cancelled = false;
    api
      .health()
      .then((h) => {
        if (!cancelled && h.language) {
          setLanguage(h.language);
          document.title = h.language.ui.brand;
        }
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  return <Ctx.Provider value={language}>{children}</Ctx.Provider>;
}

export const useLanguage = () => useContext(Ctx);
