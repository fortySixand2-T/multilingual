"""Language packs: everything that differs between the French and Spanish apps.

One codebase serves both. `Settings.language` picks a pack; code that needs a
language-specific value (content tree, STT/TTS language, voices, articles) asks
the pack instead of hardcoding French. `fr` is the default, and with it the app
behaves exactly as it did before packs existed.

Branch on pack *fields*, never on `pack.code == "es"` — `scripts/check_parity.py`
fails the build on a language-code comparison outside this package.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class LanguagePack:
    code: str  # ISO 639-1, also the STT/TTS language and the vocab word field
    name: str  # English name, for UI copy
    locale: str  # BCP-47 tag for the browser (lang attributes, speech APIs)
    content_dir: str  # content tree, relative to the repo root
    # Leading articles stripped before matching a headword in exercise text.
    articles: tuple[str, ...]
    # accent tag (ComprehensionSet.accent) -> macOS `say` voice for gen_audio.py
    say_voices: dict[str, str]
    default_accent: str
    # Ids of this pack's content start with `<id_prefix>_` or `<id_prefix>-`: a
    # future shared DB keys every content row by id, so packs must never collide.
    # "" = unprefixed (French, which predates packs).
    id_prefix: str
    # Target-language UI copy the SPA shows (input placeholders), by key.
    ui: dict[str, str]

    @property
    def content_root(self) -> Path:
        return REPO_ROOT / self.content_dir

    def owns_id(self, content_id: str) -> bool:
        p = self.id_prefix
        return not p or content_id.startswith((f"{p}_", f"{p}-"))

    @property
    def default_say_voice(self) -> str:
        return self.say_voices[self.default_accent]


PACKS: dict[str, LanguagePack] = {
    "fr": LanguagePack(
        code="fr",
        name="French",
        locale="fr-CA",  # TEF Canada; matches the Québécois default accent
        content_dir="content",
        articles=("le ", "la ", "les ", "l'", "un ", "une ", "des "),
        # Default is Québécois — the platform targets TEF Canada.
        say_voices={"qc": "Amélie", "fr": "Jacques"},
        default_accent="qc",
        id_prefix="",
        ui={
            "lookup_example": "e.g. épanouissement",
            "type_here": "écrivez ici…",
            "translate_here": "traduisez…",
            "answer_here": "Écrivez votre réponse ici…",
        },
    ),
    "es": LanguagePack(
        code="es",
        name="Spanish",
        locale="es-ES",
        content_dir="content-es",
        articles=("el ", "la ", "los ", "las ", "un ", "una ", "unos ", "unas ", "lo "),
        say_voices={"es": "Mónica", "mx": "Paulina"},
        default_accent="es",
        id_prefix="es",
        ui={
            "lookup_example": "e.g. madrugada",
            "type_here": "escribe aquí…",
            "translate_here": "traduce…",
            "answer_here": "Escribe tu respuesta aquí…",
        },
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
