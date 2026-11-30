"""Pure-unit tests for app.content.forms: JSON parsing, the non-inflecting skip,
and the example-history merge. No DB, LLM faked."""

import asyncio
import json

from app.ai.accounting import make_usage
from app.ai.interfaces import LLMResult
from app.content import forms as F


def _run(coro):
    return asyncio.run(coro)


class FakeRouter:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def run(self, profile, *, system, messages, **kw):
        self.calls.append((profile, kw))
        self.last_prompt = messages[-1].content
        return LLMResult(
            text=json.dumps(self.payload),
            provider="ollama",
            model="llama3.1",
            usage=make_usage(input_tokens=10, output_tokens=8),
        )


# --- parsing ------------------------------------------------------------------


def test_parse_forms_tolerates_fences_and_junk():
    body = (
        '{"forms": [{"label": "singular", "fr": "le chat"}, {"bad": 1}, {"label": "", "fr": "x"}]}'
    )
    text = f"```json\n{body}\n```"
    assert F._parse_forms(text) == [{"label": "singular", "fr": "le chat"}]


def test_parse_forms_caps_at_four():
    raw = {"forms": [{"label": f"l{i}", "fr": f"f{i}"} for i in range(9)]}
    assert len(F._parse_forms(json.dumps(raw))) == 4


def test_parse_examples_keeps_fr_requires_it():
    text = '{"examples": [{"fr": "Il mange.", "en": "He eats."}, {"en": "no fr"}, {"fr": "Ok"}]}'
    assert F._parse_examples(text) == [
        {"fr": "Il mange.", "en": "He eats."},
        {"fr": "Ok", "en": ""},
    ]


def test_parse_bad_json_is_empty():
    assert F._parse_forms("not json") == []
    assert F._parse_examples("{oops") == []


# --- generate_forms: the non-inflecting skip ---------------------------------


def test_generate_forms_skips_non_inflecting_pos():
    router = FakeRouter({"forms": [{"label": "x", "fr": "y"}]})
    for pos in ("adverb", "preposition", "phrase", ""):
        out, llm = _run(F.generate_forms(router, "vite", pos, ""))
        assert out == [] and llm is None
    assert router.calls == []  # no LLM call for words that don't inflect


def test_generate_forms_calls_model_for_verb():
    router = FakeRouter({"forms": [{"label": "présent", "fr": "je mange"}]})
    out, llm = _run(F.generate_forms(router, "manger", "verb", ""))
    assert out == [{"label": "présent", "fr": "je mange"}]
    assert llm is not None
    assert router.calls[0][0] == "vocab_forms"


def test_generate_forms_passes_gender_for_noun():
    router = FakeRouter({"forms": []})
    _run(F.generate_forms(router, "le chat", "noun", "m"))
    # article stripped before the model sees it; gender forwarded in the prompt
    assert "chat" in router.last_prompt and "le chat" not in router.last_prompt
    assert "Gender: m" in router.last_prompt


# --- generate_forms: rule-based agreement/elision (QA 830) --------------------


def _forms(payload, word, pos, gender=""):
    out, _ = _run(F.generate_forms(FakeRouter({"forms": payload}), word, pos, gender))
    return [f["fr"] for f in out]


def test_adjective_forms_are_bare_with_rule_plurals():
    # the QA repro: an article that disagrees with the form it sits on
    got = _forms(
        [
            {"label": "masculine", "fr": "un intéressante"},
            {"label": "feminine", "fr": "une intéressante"},
        ],
        "intéressant",
        "adjective",
    )
    assert got == ["intéressant", "intéressante", "intéressants", "intéressantes"]

    def adj(lemma, feminine):
        return _forms([{"label": "feminine", "fr": feminine}], lemma, "adjective")

    assert adj("ébouriffant", "cette ébouriffante")[:2] == ["ébouriffant", "ébouriffante"]
    assert adj("beau", "belle") == ["beau", "belle", "beaux", "belles"]
    assert adj("national", "nationale")[2] == "nationaux"
    assert adj("heureux", "heureuse")[2] == "heureux"
    assert _forms([], "facile", "adjective") == []  # nothing from the model -> nothing invented


def test_tidy_forms_corrects_stored_rows_on_read():
    stored = [
        {"label": "masculine", "fr": "un intéressante"},
        {"label": "feminine", "fr": "une intéressante"},
        {"label": "masculine plural", "fr": "des intéressants"},
        {"label": "feminine plural", "fr": "des intéressantes"},
    ]
    fixed = F.tidy_forms(stored, "intéressant", "adjective")
    assert [f["fr"] for f in fixed] == [
        "intéressant",
        "intéressante",
        "intéressants",
        "intéressantes",
    ]
    assert F.tidy_forms(fixed, "intéressant", "adjective") == fixed  # idempotent
    noun = [{"label": "singular", "fr": "un enseignant"}]
    assert F.tidy_forms(noun, "enseignant", "noun")[0]["fr"] == "l'enseignant"


def test_noun_and_verb_forms_elide():
    assert _forms(
        [{"label": "singular", "fr": "le arbre"}, {"label": "plural", "fr": "des arbres"}],
        "arbre",
        "noun",
        "m",
    ) == ["l'arbre", "les arbres"]
    assert _forms([{"label": "singular", "fr": "le héros"}], "héros", "noun", "m") == ["le héros"]
    assert _forms(
        [
            {"label": "présent", "fr": "je habite"},
            {"label": "passé composé", "fr": "ai habité"},  # dropped pronoun restored
            {"label": "futur", "fr": "j’habiterai"},
        ],
        "habiter",
        "verb",
    ) == ["j'habite", "j'ai habité", "j'habiterai"]
    assert _forms([{"label": "présent", "fr": "je hais"}], "haïr", "verb") == ["je hais"]
    assert _forms([{"label": "présent", "fr": "je me amuse"}], "s'amuser", "verb") == ["je m'amuse"]


def test_forms_drop_non_latin_script():
    assert _forms([{"label": "présent", "fr": "j'吃"}], "manger", "verb") == []


# --- generate_forms: impersonal verbs never get a "je" rescue (QA 850) --------


def test_impersonal_verbs_keep_il_not_je():
    assert _forms(
        [
            {"label": "présent", "fr": "pleut"},
            {"label": "passé composé", "fr": "a plu"},
            {"label": "futur", "fr": "pleuvra"},
            {"label": "imparfait", "fr": "pleuvait"},
        ],
        "pleuvoir",
        "verb",
    ) == ["pleut", "a plu", "pleuvra", "pleuvait"]
    assert _forms([{"label": "présent", "fr": "neige"}], "neiger", "verb") == ["neige"]
    # a model reply that already includes "il" is untouched either way
    assert _forms([{"label": "présent", "fr": "il faut"}], "falloir", "verb") == ["il faut"]


# --- generate_forms: invariable adjectives never take -e/-s (QA 851) ---------


def test_invariable_adjective_never_gets_a_fabricated_plural_or_feminine():
    got = _forms(
        [
            {"label": "masculine", "fr": "marron"},
            {"label": "feminine", "fr": "marronne"},
        ],
        "marron",
        "adjective",
    )
    assert got == ["marron", "marron", "marron", "marron"]
    # a regular adjective is unaffected by the invariable-word check
    assert _forms([{"label": "feminine", "fr": "heureuse"}], "heureux", "adjective") == [
        "heureux",
        "heureuse",
        "heureux",
        "heureuses",
    ]


# --- generate_forms: "avoir X" idioms keep their complement (QA 852) ---------


def test_avoir_idiom_keeps_its_complement():
    got = _forms(
        [
            {"label": "présent", "fr": "j'ai"},
            {"label": "passé composé", "fr": "j'ai eu"},
            {"label": "futur", "fr": "j'aurai"},
            {"label": "imparfait", "fr": "j'avais"},
        ],
        "avoir faim",
        "verb",
    )
    assert got == ["j'ai faim", "j'ai eu faim", "j'aurai faim", "j'avais faim"]
    got2 = _forms([{"label": "présent", "fr": "j'ai"}], "avoir besoin de", "verb")
    assert got2 == ["j'ai besoin de"]


def test_avoir_idiom_partial_complement_overlap_not_duplicated():
    # a reply that already has a partial complement must not get the full one
    # appended again ("j'ai besoin besoin de")
    got = _forms([{"label": "présent", "fr": "j'ai besoin"}], "avoir besoin de", "verb")
    assert got == ["j'ai besoin"]


def test_reflexive_lemma_second_word_is_not_treated_as_a_complement():
    # "se laver" must not have "laver" appended as if it were a fixed complement
    assert _forms([{"label": "présent", "fr": "je me lave"}], "se laver", "verb") == ["je me lave"]


# --- generate_forms: reflexive passé composé uses être + clitic (QA 853) -----


def test_reflexive_passe_compose_uses_etre_and_restores_clitic():
    got = _forms(
        [
            {"label": "présent", "fr": "je me lève"},
            {"label": "passé composé", "fr": "j'ai levé"},
            {"label": "futur", "fr": "je me lèverai"},
            {"label": "imparfait", "fr": "je me levais"},
        ],
        "se lever",
        "verb",
    )
    assert got == ["je me lève", "je me suis levé", "je me lèverai", "je me levais"]
    assert _forms([{"label": "passé composé", "fr": "j'ai amusé"}], "s'amuser", "verb") == [
        "je me suis amusé"
    ]
    # an already-correct reply (or a stored row tidied before) is left as is
    correct = [{"label": "passé composé", "fr": "je me suis levé"}]
    assert F.tidy_forms(correct, "se lever", "verb") == correct
    # other tenses for reflexive verbs are untouched by the être rewrite
    assert _forms([{"label": "présent", "fr": "je me dépêche"}], "se dépêcher", "verb") == [
        "je me dépêche"
    ]


# --- generate_examples: variety knobs ----------------------------------------


def test_generate_examples_uses_high_temperature_and_caps_count():
    router = FakeRouter({"examples": [{"fr": f"S{i}", "en": f"E{i}"} for i in range(5)]})
    out, llm = _run(F.generate_examples(router, "chat", "cat", count=2))
    assert len(out) == 2  # capped at the requested count
    assert router.calls[0][0] == "vocab_examples"
    assert router.calls[0][1]["temperature"] == 0.9  # variety over determinism


def test_generate_examples_empty_word_no_call():
    router = FakeRouter({"examples": []})
    out, llm = _run(F.generate_examples(router, "   ", "cat"))
    assert out == [] and llm is None and router.calls == []


# --- merge_examples: rolling history -----------------------------------------


def test_merge_prepends_dedupes_and_caps():
    history = [{"fr": "A", "en": "a"}, {"fr": "B", "en": "b"}]
    fresh = [{"fr": "C", "en": "c"}, {"fr": "a", "en": "dup-diff-case"}]
    merged = F.merge_examples(history, fresh)
    # fresh is prepended (newest first); the fresh "a" wins the case-insensitive dedupe
    # against the older "A", which is dropped; "B" stays.
    assert [e["fr"] for e in merged] == ["C", "a", "B"]


def test_merge_caps_at_max_history():
    history = [{"fr": f"H{i}", "en": ""} for i in range(F.MAX_EXAMPLE_HISTORY)]
    merged = F.merge_examples(history, [{"fr": "NEW", "en": ""}])
    assert len(merged) == F.MAX_EXAMPLE_HISTORY
    assert merged[0]["fr"] == "NEW"  # newest kept, oldest dropped


# --- Spanish: labels, compound tenses, reflexive pronoun (QA 1260) -----------


def test_spanish_forms_get_readable_labels_and_drop_compound_tenses(spanish):
    got = F.tidy_forms(
        [
            {"label": "presente", "fr": "yo tengo"},
            {"label": "pretérito_indefinido", "fr": "yo he tenido"},
            {"label": "futuro", "fr": "yo tendré"},
        ],
        "tener",
        "verb",
    )
    assert got == [
        {"label": "presente", "fr": "yo tengo"},
        {"label": "futuro", "fr": "yo tendré"},
    ]
    assert F.tidy_forms([{"label": "pretérito_indefinido", "fr": "yo fui"}], "ir", "verb") == [
        {"label": "pretérito indefinido", "fr": "yo fui"}
    ]


def test_spanish_pronominal_verb_keeps_its_reflexive_pronoun(spanish):
    got = F.tidy_forms(
        [{"label": "futuro", "fr": "yo levantaré"}, {"label": "presente", "fr": "yo me levanto"}],
        "levantarse",
        "verb",
    )
    assert [f["fr"] for f in got] == ["yo me levantaré", "yo me levanto"]
