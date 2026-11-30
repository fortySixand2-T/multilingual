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
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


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
        piper_word_voice="/app/voices/es_ES-davefx-medium.onnx",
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
        readiness_counts_diplomas=True,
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
