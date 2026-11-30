import { FRENCH, useLanguage } from "./language";

const BY_SA = "https://creativecommons.org/licenses/by-sa/4.0/";

// Wiktionary and the pack's lexicon source (French: Lexique; Spanish: wordfreq) are
// CC BY-SA 4.0: credit, licence link and a note that the data was changed (QA 1192).
// The full notice is app/content/data/NOTICE.md. The lexicon source is credited only
// where the pack has a lexicon.
export default function Credits() {
  const { has_lexicon = true, lexicon_credit = FRENCH.lexicon_credit } = useLanguage();
  return (
    <footer className="credits muted">
      Word meanings adapted and shortened from{" "}
      <a href="https://en.wiktionary.org" target="_blank" rel="noreferrer">Wiktionary</a>
      {has_lexicon && lexicon_credit ? (
        <>
          ; {lexicon_credit.what} from{" "}
          <a href={lexicon_credit.url} target="_blank" rel="noreferrer">{lexicon_credit.name}</a>. Both are licensed
        </>
      ) : (
        <>. Licensed</>
      )}{" "}
      <a href={BY_SA} target="_blank" rel="noreferrer">CC BY-SA 4.0</a>.
    </footer>
  );
}
