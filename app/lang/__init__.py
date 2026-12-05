"""Language packs: everything that differs between the French and Spanish apps.

One codebase serves both. `Settings.language` picks a pack; code that needs a
language-specific value (content tree, STT/TTS language, voices, articles) asks
the pack instead of hardcoding French. `fr` is the default, and with it the app
behaves exactly as it did before packs existed.

Branch on pack *fields*, never on `pack.code == "es"` — `scripts/check_parity.py`
fails the build on a language-code comparison outside this package.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _french_regular(head: str, forms: tuple[str, ...]) -> bool:
    """The -er verbs (all but aller; spelling changes such as j'achète included) and the
    -ir verbs that take -issons (finir)."""
    if head.endswith("er") and head != "aller":
        return True
    return head.endswith("ir") and forms[3] == head[:-2] + "issons"


_SPANISH_ENDINGS = {
    "ar": ("o", "as", "a", "amos", "áis", "an"),
    "er": ("o", "es", "e", "emos", "éis", "en"),
    "ir": ("o", "es", "e", "imos", "ís", "en"),
}


def _spanish_regular(head: str, forms: tuple[str, ...]) -> bool:
    """Every form is the stem plus its -ar / -er / -ir ending (hablo, comes, vivimos);
    a stem change (pienso) or an irregular yo form (tengo) is irregular."""
    endings = _SPANISH_ENDINGS.get(head[-2:])
    return bool(endings) and forms == tuple(head[:-2] + e for e in endings)


_VOWELS = "aeiouäöüy"


def _german_stem_takes_e(stem: str) -> bool:
    """arbeit-est, red-et, atm-et, rechn-et: a stem in -t / -d, or in -m / -n after a
    consonant other than l, r, m, n or a lengthening h (lern-t, kämm-t, wohn-t)."""
    if stem.endswith(("t", "d")):
        return True
    if len(stem) < 3 or stem[-1] not in "mn":
        return False
    before = stem[-2]
    return before not in _VOWELS + "lrmn" and not (before == "h" and stem[-3] in _VOWELS)


def _german_regular(head: str, forms: tuple[str, ...]) -> bool:
    """Weak verbs: the stem plus e, st, t, en, t, en (mache, machst), with an e before
    st / t after a -t- / -d- stem (arbeitest, arbeitet), a bare t after s / ß / z / x
    (tanzt, heißt), and -eln / -ern verbs on their n-less stem (wanderst, lächle). A
    vowel change (fährst, siehst) or a stem change (habe, hast) is irregular. A person
    the verb lacks ("" — es regnet has only er / sie / es) is not judged."""
    if head.endswith(("eln", "ern")):
        stem = head[:-1]  # wander, lächel
        ich = {stem + "e", stem[:-2] + stem[-1] + "e"}  # wandere / lächle
        du, er = stem + "st", stem + "t"
    elif head.endswith("en"):
        stem = head[:-2]
        e = "e" if _german_stem_takes_e(stem) else ""
        ich, er = {stem + "e"}, stem + e + "t"
        du = stem + ("t" if stem.endswith(("s", "ß", "z", "x")) else e + "st")
    else:
        return False
    want = (ich, {du}, {er}, {head}, {er}, {head})
    return all(f in w for f, w in zip(forms, want, strict=True) if f)


def _endings(gender: str, *endings: str) -> tuple[tuple[str, str, Mapping[str, str]], ...]:
    return tuple((e, gender, {}) for e in endings)


def _but(gender: str, *words: str) -> dict[str, str]:
    """Exceptions to an ending's gender: each of `words` has `gender` instead."""
    return dict.fromkeys(words, gender)


@dataclass(frozen=True)
class Lexis:
    """The word grammar the lexicon readers need (My deck lookup, verb tables, gender).
    The defaults are French."""

    # Articles stripped off a typed word to get its lemma; longest first ("de la ").
    lemma_articles: tuple[str, ...] = (
        "de la ",
        "de l'",
        "l'",
        "d'",
        "le ",
        "la ",
        "les ",
        "un ",
        "une ",
        "des ",
    )
    # Articles that say a noun's gender, by gender.
    gendered_articles: tuple[tuple[str, tuple[str, ...]], ...] = (
        ("m", ("le ", "un ")),
        ("f", ("la ", "une ", "de la ")),
    )
    # The noun genders this language has ("mf" — both forms — is allowed on top).
    genders: tuple[str, ...] = ("m", "f")
    # A masculine article before these says nothing: Spanish "el agua" is feminine.
    neutral_masculine_before: tuple[str, ...] = ()
    # Articles of a plural noun, dropped when its singular becomes the card (les livres).
    plural_articles: tuple[str, ...] = ("les", "des")
    # Noun endings reliable enough to beat a model's gender guess, first match wins:
    # (ending, gender, the exceptions: word -> its real gender).
    gender_suffixes: tuple[tuple[str, str, Mapping[str, str]], ...] = (
        ("age", "m", _but("f", "cage", "image", "nage", "page", "plage", "rage")),
        ("eau", "m", _but("f", "eau", "peau")),
        *_endings("f", "tion", "sion", "aison", "ité", "té", "ette", "ance", "ence", "ude", "esse"),
        *_endings("m", "ment", "isme", "phone", "scope", "oir"),
    )
    # Accent folding keeps these letters (Spanish ñ: año is no "ano").
    fold_keeps: str = ""
    # Respell writes the œ ligature (boeuf -> bœuf).
    oe_ligature: bool = True
    # Correct words the forms table lacks, which respell would take for a misspelling.
    keep_as_typed: frozenset[str] = frozenset({"du", "des"})
    # Present tense: the subject and the reflexive pronoun of each person.
    persons: tuple[str, ...] = ("je", "tu", "il / elle / on", "nous", "vous", "ils / elles")
    reflexives: tuple[str, ...] = ("me", "te", "se", "nous", "vous", "se")
    # A pronominal verb's prefix (se lever) or its infinitive's suffix (levantarse).
    pronominal_prefixes: tuple[str, ...] = ("se ", "s'")
    pronominal_suffix: str = ""
    # Verb-second order: a verb phrase ends in its infinitive (Angst haben), and the
    # conjugated verb comes straight after the subject, before the reflexive, the rest
    # of the phrase and a separable particle (ich ziehe mich an, ich habe Angst).
    verb_second: bool = False
    # Separable verb particles, longest first: aufstehen is stehen with "auf", sent to
    # the end of the clause (ich stehe auf) and judged regular or not by stehen. Split
    # only when the verb table has the base verb, or conjugates the whole verb with
    # the particle already last; antworten is no an- verb.
    separable_prefixes: tuple[str, ...] = ()
    # je / me / te / se elide before these (j'achète), but not before the h aspiré of
    # these verbs (je hais).
    elides_before: str = "aeiouyâàéèêëîïôûùœh"
    h_aspire: frozenset[str] = frozenset(
        {"haïr", "hurler", "heurter", "hausser", "hacher", "harceler", "hâter", "hanter"}
    )
    # Impersonal verbs have one form, with this subject.
    impersonal: frozenset[str] = frozenset({"falloir", "valoir mieux", "pleuvoir", "neiger"})
    impersonal_subject: str = "il"
    # (infinitive, its six present forms) -> True for a verb the decks call regular.
    regular: Callable[[str, tuple[str, ...]], bool] = _french_regular
    # Whether forms.tidy_forms applies its French agreement and elision fixes.
    tidy_forms: bool = True
    # Whether a noun's headword is capitalised (German Hund, not hund).
    capitalize_nouns: bool = False
    # Whether a word the lexicon lacks is refused rather than glossed by the model (a
    # French word typed into the Spanish deck). Off for French: Lexique misses real words.
    require_known_word: bool = False
    # Past participles for the content coverage check: the prefix a participle takes
    # (German ge-: gekauft, geschlagen) and the verb prefixes that take none
    # (verkauft, bezahlt). Empty for a pack whose participles it does not model.
    participle_prefix: str = ""
    inseparable_prefixes: tuple[str, ...] = ()
    # Whether nouns join into closed compounds headed by their last part, so
    # "Gehaltsabrechnung" shows the word Abrechnung.
    compounds: bool = False
    # The lexicon's source beside Wiktionary, credited in the footer: what it gives,
    # its name and its URL.
    credit: tuple[str, str, str] = (
        "word gender and frequency",
        "Lexique 3",
        "http://www.lexique.org",
    )


@dataclass(frozen=True)
class LanguagePack:
    code: str  # ISO 639-1, also the STT/TTS language and the vocab word field
    name: str  # English name, for UI copy and LLM-facing text ("simple French")
    locale: str  # BCP-47 tag for the browser (lang attributes, speech APIs)
    content_dir: str  # content tree, relative to the repo root
    # Leading articles stripped before matching a headword in exercise text.
    articles: tuple[str, ...]
    # Leading articles (and partitives) the speaking vocab review strips from a word
    # before matching it to a course card; longest first, so "de la " beats "la ".
    review_articles: tuple[str, ...]
    # accent tag (ComprehensionSet.accent) -> macOS `say` voice for gen_audio.py
    say_voices: dict[str, str]
    default_accent: str
    # Ids of this pack's content start with `<id_prefix>_` or `<id_prefix>-`: a
    # future shared DB keys every content row by id, so packs must never collide.
    # "" = unprefixed (French, which predates packs).
    id_prefix: str
    # Target-language UI copy the SPA shows (input placeholders), by key.
    ui: dict[str, str]
    # Default Piper voices (paths in the image): sentences, and isolated words.
    piper_voice: str
    piper_word_voice: str
    # Where this pack's LLM prompts live: "" = the prompt files themselves (French),
    # else a same-named file in a sibling dir of each prompts dir (prompts/es/…).
    prompt_dir: str
    # The free-conversation openers, spoken as-is (no LLM call), and their English.
    canned_openers: dict[str, str]
    canned_openers_en: dict[str, str]
    # Speaking topic section -> the exam task it rehearses, named in the examiner framing.
    speaking_sections: dict[str, str]
    # Dir of the lexicon tables (`<code>_gloss.tsv.gz`, `_forms`, `_conj`, `_gender`)
    # behind My-deck lookup and word extras; None = no lexicon yet, those features off.
    lexicon_dir: str | None = None
    # Finished diploma mocks (points per skill) count toward the Readiness card too.
    # False keeps the French behavior: diploma points aren't CLB bands, so they don't.
    readiness_counts_diplomas: bool = False
    # Letters a typed answer may spell out, with their spelling (German ä as "ae" on a
    # keyboard without it): both sides are compared spelled out, so Strasse = Straße,
    # but schon is still no schön. Empty: letters compare as typed.
    typed_spellings: dict[str, str] = field(default_factory=dict)
    lexis: Lexis = Lexis()

    @property
    def content_root(self) -> Path:
        return REPO_ROOT / self.content_dir

    @property
    def levels(self) -> list[str]:
        """The levels authored so far: content dirs with a path.yaml."""
        return sorted(p.parent.name for p in self.content_root.glob("*/path.yaml"))

    @property
    def cross_level_exams(self) -> list[str]:
        """Exam-only content dirs (no path.yaml), e.g. the TEF Canada mock in `tef/`."""
        return sorted(
            p.parent.name
            for p in self.content_root.glob("*/exam")
            if not (p.parent / "path.yaml").exists()
        )

    def owns_id(self, content_id: str) -> bool:
        p = self.id_prefix
        return not p or content_id.startswith((f"{p}_", f"{p}-"))

    @property
    def default_say_voice(self) -> str:
        return self.say_voices[self.default_accent]

    @property
    def noun_genders(self) -> tuple[str, ...]:
        """The gender values a noun may carry here: the language's genders plus "mf"."""
        return (*self.lexis.genders, "mf")

    @property
    def has_lexicon(self) -> bool:
        return self.lexicon_dir is not None

    def lexicon_path(self, name: str) -> Path | None:
        """This pack's lexicon table `name` ("gloss.tsv.gz" -> data/fr_gloss.tsv.gz)."""
        return REPO_ROOT / self.lexicon_dir / f"{self.code}_{name}" if self.has_lexicon else None

    def prompt_path(self, french: Path) -> Path:
        """This pack's version of the French prompt file `french`."""
        return french.parent / self.prompt_dir / french.name if self.prompt_dir else french


PACKS: dict[str, LanguagePack] = {
    "fr": LanguagePack(
        code="fr",
        name="French",
        locale="fr-CA",  # TEF Canada; matches the Québécois default accent
        content_dir="content",
        articles=("le ", "la ", "les ", "l'", "un ", "une ", "des "),
        review_articles=(
            "de la ",
            "de l'",
            "l'",
            "d'",
            "le ",
            "la ",
            "les ",
            "un ",
            "une ",
            "des ",
            "du ",
            "au ",
            "aux ",
        ),
        # Default is Québécois — the platform targets TEF Canada.
        say_voices={"qc": "Amélie", "fr": "Jacques"},
        default_accent="qc",
        id_prefix="",
        ui={
            "brand": "TEF Prep",
            "brand_mark": "🍁",
            "lookup_example": "e.g. épanouissement",
            "type_here": "écrivez ici…",
            "translate_here": "traduisez…",
            "answer_here": "Écrivez votre réponse ici…",
            "exam": "TEF",
            "scale": "CLB",
            "estimate": "CLB estimate",
            "goal_label": "target: CLB 7 (≈ B2)",
            "topic_sets": "TCF",  # the `exam: tcf` short-document reading sets
        },
        piper_voice="/app/voices/fr_FR-upmc-medium.onnx",
        # upmc reads sentences well but garbles single words (Whisper recognized 5/24
        # test words vs 18/24 for siwis), so words get their own voice.
        piper_word_voice="/app/voices/fr_FR-siwis-medium.onnx",
        prompt_dir="",
        canned_openers={
            "conversation": (
                "Bonjour ! Je suis content de discuter avec vous aujourd'hui. "
                "De quoi avez-vous envie de parler ?"
            ),
            "examiner": (
                "Bonjour ! Nous allons faire un peu de conversation en français. "
                "Pour commencer, pouvez-vous vous présenter en quelques mots ?"
            ),
        },
        canned_openers_en={
            "conversation": (
                "Hello! I'm glad to be chatting with you today. What would you like to talk about?"
            ),
            "examiner": (
                "Hello! We're going to do a bit of conversation in French. "
                "To start, could you introduce yourself in a few words?"
            ),
        },
        speaking_sections={
            "A": "TEF Expression Orale — Section A: obtenir des informations",
            "B": "TEF Expression Orale — Section B: donner son opinion",
        },
        lexicon_dir="app/content/data",
    ),
    "es": LanguagePack(
        code="es",
        name="Spanish",
        locale="es-ES",
        content_dir="content-es",
        articles=("el ", "la ", "los ", "las ", "un ", "una ", "unos ", "unas ", "lo "),
        review_articles=("el ", "la ", "los ", "las ", "un ", "una ", "unos ", "unas ", "lo "),
        say_voices={"es": "Mónica", "mx": "Paulina"},
        default_accent="es",
        id_prefix="es",
        ui={
            "brand": "DELE Prep",
            "brand_mark": "🇪🇸",
            "lookup_example": "e.g. madrugada",
            "type_here": "escribe aquí…",
            "translate_here": "traduce…",
            "answer_here": "Escribe tu respuesta aquí…",
            "exam": "DELE",
            "scale": "Band",
            "estimate": "level estimate",
            "goal_label": "",  # no single target level: the result shows its own CEFR level
            "topic_sets": "Short-text",  # the TCF twins: no Spanish exam has this paper
        },
        piper_voice="/app/voices/es_ES-davefx-medium.onnx",
        # sharvard (speaker 0) for isolated words: Whisper heard 59/80 course words
        # vs davefx 52/80 (bench/voices/README.md) — the French upmc/siwis split.
        piper_word_voice="/app/voices/es_ES-sharvard-medium.onnx",
        prompt_dir="es",
        canned_openers={
            "conversation": "¡Hola! Me alegro de charlar con usted hoy. ¿De qué le apetece hablar?",
            "examiner": (
                "¡Hola! Vamos a conversar un poco en español. "
                "Para empezar, ¿puede presentarse en pocas palabras?"
            ),
        },
        canned_openers_en={
            "conversation": (
                "Hello! I'm glad to be chatting with you today. What would you like to talk about?"
            ),
            "examiner": (
                "Hello! We're going to have a little conversation in Spanish. "
                "To start, could you introduce yourself in a few words?"
            ),
        },
        speaking_sections={
            "A": "DELE Expresión e interacción orales — Tarea A: obtener información",
            "B": "DELE Expresión e interacción orales — Tarea B: argumentar una opinión",
        },
        lexicon_dir="app/content/data",
        readiness_counts_diplomas=True,
        lexis=Lexis(
            lemma_articles=("el ", "la ", "los ", "las ", "un ", "una ", "unos ", "unas "),
            gendered_articles=(("m", ("el ", "un ")), ("f", ("la ", "una "))),
            neutral_masculine_before=("a", "á", "ha", "há"),
            plural_articles=("los", "las", "unos", "unas"),
            gender_suffixes=(
                *_endings("f", "ción", "sión", "dad", "tad", "tud", "umbre"),
                *_endings("m", "ismo", "aje", "miento"),
            ),
            fold_keeps="ñ",
            oe_ligature=False,
            keep_as_typed=frozenset(),
            persons=(
                "yo",
                "tú",
                "él / ella / usted",
                "nosotros",
                "vosotros",
                "ellos / ellas / ustedes",
            ),
            reflexives=("me", "te", "se", "nos", "os", "se"),
            pronominal_prefixes=(),
            pronominal_suffix="se",
            elides_before="",
            h_aspire=frozenset(),
            impersonal=frozenset({"llover", "nevar", "granizar", "lloviznar"}),
            impersonal_subject="",
            regular=_spanish_regular,
            tidy_forms=False,
            require_known_word=True,
            credit=("word frequency", "wordfreq", "https://github.com/rspeer/wordfreq"),
        ),
    ),
    "de": LanguagePack(
        code="de",
        name="German",
        locale="de-DE",  # Standard German (Germany)
        content_dir="content-de",
        articles=("der ", "die ", "das ", "ein ", "eine "),
        review_articles=(
            "der ",
            "die ",
            "das ",
            "den ",
            "dem ",
            "des ",
            "ein ",
            "eine ",
            "einen ",
            "einem ",
            "einer ",
            "eines ",
        ),
        say_voices={"de": "Anna"},
        default_accent="de",
        id_prefix="de",
        # No exam family is chosen yet: the copy names none (the mocks are level
        # practice mocks), so a Goethe / telc / ÖSD format can be added later.
        ui={
            "brand": "Deutsch Prep",
            "brand_mark": "🇩🇪",
            "lookup_example": "e.g. Feierabend",
            "type_here": "hier schreiben…",
            "translate_here": "übersetzen…",
            "answer_here": "Schreiben Sie Ihre Antwort hier…",
            "exam": "German exam",
            "scale": "Band",
            "estimate": "level estimate",
            "goal_label": "",
            "topic_sets": "Short-text",
        },
        piper_voice="/app/voices/de_DE-thorsten-medium.onnx",
        piper_word_voice="/app/voices/de_DE-thorsten-medium.onnx",
        prompt_dir="de",
        canned_openers={
            "conversation": (
                "Hallo! Schön, dass wir heute miteinander sprechen. Worüber möchten Sie reden?"
            ),
            "examiner": (
                "Guten Tag! Wir unterhalten uns jetzt ein bisschen auf Deutsch. "
                "Können Sie sich zuerst kurz vorstellen?"
            ),
        },
        canned_openers_en={
            "conversation": (
                "Hello! I'm glad we're talking today. What would you like to talk about?"
            ),
            "examiner": (
                "Good day! We're going to have a little conversation in German. "
                "Could you briefly introduce yourself first?"
            ),
        },
        speaking_sections={
            "A": "Mündlicher Ausdruck — Teil A: Informationen erfragen",
            "B": "Mündlicher Ausdruck — Teil B: eine Meinung vertreten",
        },
        # Wiktionary + wordfreq tables built by scripts/build_lexicon_de.py: lowercase
        # keys (lookup lowercases), so der Hund is found as "hund".
        lexicon_dir="app/content/data",
        readiness_counts_diplomas=True,
        typed_spellings={"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"},
        lexis=Lexis(
            # Every case: a card may be typed as "den Tisch" or "einem Kind".
            lemma_articles=(
                "der ",
                "die ",
                "das ",
                "den ",
                "dem ",
                "des ",
                "einem ",
                "einen ",
                "einer ",
                "eines ",
                "eine ",
                "ein ",
            ),
            # The articles a card is typed with that say its gender. "ein", "dem" and
            # "des" are m or n, and "der" is also a feminine dative: those say nothing.
            gendered_articles=(
                ("m", ("der ", "einen ")),
                ("f", ("die ", "eine ")),
                ("n", ("das ",)),
            ),
            genders=("m", "f", "n"),
            plural_articles=("die",),
            gender_suffixes=(
                # Masculine nouns (and their compounds) the endings below would misread.
                *_endings("m", "sprung", "schwung", "aum", "kuchen", "knochen"),
                *_endings("f", "ung", "heit", "keit", "schaft", "tät"),
                (
                    "ion",
                    "f",
                    {**_but("m", "spion", "skorpion", "champion"), **_but("n", "stadion")},
                ),
                (
                    "ik",
                    "f",
                    {**_but("m", "katholik", "atlantik", "pazifik"), **_but("n", "mosaik")},
                ),
                *_endings("n", "chen", "lein"),
                ("um", "n", _but("m", "konsum", "irrtum", "reichtum", "rum")),
                ("ment", "n", _but("m", "moment", "zement", "konsument")),
                *_endings("m", "ismus"),
                ("ling", "m", _but("n", "bowling", "recycling", "styling")),
            ),
            # ä ö ü ß are letters of their own: schon is no "schön".
            fold_keeps="äöüß",
            oe_ligature=False,
            keep_as_typed=frozenset(),
            persons=("ich", "du", "er / sie / es", "wir", "ihr", "sie / Sie"),
            reflexives=("mich", "dich", "sich", "uns", "euch", "sich"),
            pronominal_prefixes=("sich ",),
            verb_second=True,
            separable_prefixes=(
                *("zusammen", "herein", "heraus", "hinein", "hinaus", "vorbei", "weiter"),
                *("zurück", "herum", "kennen", "statt", "fest", "fern", "frei", "heim"),
                *("hoch", "fort", "nach", "teil", "auf", "aus", "bei", "ein", "her"),
                *("hin", "los", "mit", "vor", "weg", "ab", "an", "zu"),
            ),
            elides_before="",
            h_aspire=frozenset(),
            impersonal=frozenset({"regnen", "schneien"}),
            impersonal_subject="es",
            regular=_german_regular,
            tidy_forms=False,
            capitalize_nouns=True,
            participle_prefix="ge",
            inseparable_prefixes=("miss", "emp", "ent", "zer", "be", "er", "ge", "ver"),
            compounds=True,
            # Wiktionary's German entries are many; only a word it has is a word.
            require_known_word=True,
            credit=("word frequency", "wordfreq", "https://github.com/rspeer/wordfreq"),
        ),
    ),
}


def get_pack(code: str) -> LanguagePack:
    try:
        return PACKS[code]
    except KeyError:
        raise ValueError(f"unknown language {code!r}; one of {sorted(PACKS)}") from None


def current_pack() -> LanguagePack:
    from app.config.settings import get_settings

    return get_pack(get_settings().language)


@functools.cache
def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def read_prompt(french: Path) -> str:
    """The current pack's text of the prompt whose French file is `french`."""
    return _read(current_pack().prompt_path(french))
