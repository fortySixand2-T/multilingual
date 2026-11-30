"""The Wiktionary meaning table (app/content/dictionary.py) and the rules that build it
(scripts/build_gloss_table.py)."""

from __future__ import annotations

from app.content import dictionary
from app.content import enrich as E
from scripts.build_gloss_table import gloss, translations


def test_two_meaning_words_get_both():
    """QA 1101: the model said pêche was "fruit"."""
    assert dictionary.entry("pêche")["en"].startswith("peach, fishing")
    assert dictionary.entry("livre")["en"].startswith("book, pound")


def test_usual_part_of_speech_is_picked_unless_asked():
    assert dictionary.entry("pendant")["pos"] == "preposition"
    assert dictionary.entry("pendant", pos="noun")["pos"] == "noun"
    assert dictionary.entry("pendant", pos="conjunction") is None
    assert dictionary.entry("Été")["en"] == "summer"  # the verb reading is only a form


def test_unknown_word_is_not_in_the_dictionary():
    assert dictionary.entry("zorglub") is None


def test_translations_keep_short_meanings_and_drop_definitions():
    assert translations("a computer, a computing device.") == ["computer", "computing device"]
    assert translations("great (i.e. important, outstanding)") == ["great"]
    assert translations("liberty, freedom. 1688") == ["liberty", "freedom"]
    assert translations("good as opposed to evil") == []
    assert translations("The most common adverb of negation, typically not, don't") == []
    assert translations("coach, or privately hired") == ["coach"]


def test_gloss_takes_each_entrys_first_sense_first_without_repeats():
    peach = {0: ["peach"], 1: ["form", "energy"]}
    fishing = {0: ["fishing", "angling"]}
    assert gloss([peach, fishing]) == "peach, fishing, angling"
    assert gloss([{0: ["to remove", "take off"], 1: ["to take off"]}]) == "to remove, take off"
    law = {0: ["law (legal code)"], 1: ["law (scientific principle)"]}
    assert gloss([law]) == "law (legal code)"


def test_extra_senses_must_be_everyday_and_near_the_top():
    """QA 1145: fraise was "strawberry, bulwark", foule "crowd, oppression"."""
    assert gloss([{0: ["strawberry"]}, {0: ["bulwark", "palisade"]}]) == "strawberry"
    assert gloss([{0: ["salmon (fish)"], 1: ["wingtip (of an aircraft)"]}]) == "salmon (fish)"
    # a definition we couldn't use still holds its place: oppression is a 2nd sense
    assert gloss([{0: ["crowd"]}, {0: [], 1: ["oppression"]}]) == "crowd"
    assert dictionary.entry("plaindre")["en"] == "to pity"  # se plaindre: to complain
    assert dictionary.entry("file")["en"] == "line, queue"  # not Belgian "traffic jam"


def test_glosses_share_one_house_style():
    """QA 1147: "Chaste", "Faith", "onion (Allium cepa)", "carotte" in an English gloss."""
    assert dictionary.entry("foi")["en"] == "faith"
    assert dictionary.entry("sage")["en"] == "wise"
    assert dictionary.entry("jeudi")["en"] == "Thursday"
    assert dictionary.entry("oignon")["en"].startswith("onion,")
    assert dictionary.entry("brun")["en"] == "brown"
    assert "carotte" not in dictionary.entry("carotte")["en"]
    assert dictionary.entry("passion")["en"].startswith("passion")  # a cognate is kept
    assert dictionary.entry("grimper")["en"] == "to climb, to climb up"
    assert dictionary.entry("pouvoir")["en"].startswith("can, may")
    assert dictionary.entry("eau")["en"] == "water"  # not "water, colorless, In particular"


def test_accentless_word_is_ambiguous_only_between_dictionary_words():
    assert dictionary.ambiguous("peche")  # pêche, péché
    assert not dictionary.ambiguous("pêche")  # typed as a word
    assert not dictionary.ambiguous("maison")


def test_a_long_leading_definition_is_cut_where_it_describes():
    """QA 1146: marteau was "rapper, door knocker": its first sense is a definition."""
    assert translations("a hammer used for pounding", describing=True) == ["hammer"]
    assert translations("a hammer used for pounding") == []  # only a noun's leading sense
    assert translations("a person who runs errands", describing=True) == []  # too generic


def test_a_sense_under_a_header_is_the_line_below_it():
    """QA 1144: nous is "the plural personal pronoun …:" then "we"."""
    from scripts.build_gloss_table import _header_child

    assert _header_child(["the plural personal pronoun in the first person:", "we"]) == "we"
    assert _header_child(["a hammer", "a tool"]) == "a hammer"


def test_everyday_meanings_lead_for_common_words():
    """QA 1144 / 1146 / 1162: the table gives the meaning and part of speech a learner
    means for the most frequent words."""
    for word, pos, en in (
        ("nous", "pronoun", "we, us"),
        ("son", "adjective", "his, her"),
        ("leur", "pronoun", "their"),
        ("pas", "adverb", "not"),
        ("chez", "preposition", "at the home of"),
        ("sinon", "conjunction", "otherwise"),
        ("sujet", "noun", "subject"),
        ("plan", "noun", "plan"),
        ("truc", "noun", "thing"),
        ("marteau", "noun", "hammer"),
        ("file", "noun", "line"),
        ("moyen", "adjective", "middle"),
        ("bête", "adjective", "stupid"),
        ("vide", "adjective", "empty"),
    ):
        got = dictionary.entry(word)
        assert (got["pos"], got["en"].split(", ")[0]) == (pos, en.split(", ")[0]), word
        assert got["en"].startswith(en), word


def test_known_good_rows_do_not_regress():
    for word, en in (
        ("pendant", "during, throughout"),
        ("bien", "well"),
        ("car", "as, since"),
        ("désolé", "desolate"),
        ("falloir", "to need"),
    ):
        assert dictionary.entry(word)["en"].startswith(en), word


def test_gender_follows_the_common_sense():
    """QA 1163: le vase (not the silt, f) and la physique."""
    table = E.GenderTable.load()
    assert (table.get("vase"), table.get("physique")) == ("m", "f")


async def _enrich(word):
    return (await E.enrich(None, word))[0]


def test_pos_stays_the_dictionarys_when_the_gloss_is_for_it():
    """QA 1161: pas was an adverb glossed "step, pace, strait" (the noun's meaning)."""
    import asyncio

    pas = asyncio.run(_enrich("pas"))
    assert (pas.pos, pas.en) == ("adverb", "not")
    assert asyncio.run(_enrich("le pas")).pos == "noun"
    assert asyncio.run(_enrich("son")).pos == "adjective"


def test_a_typed_article_picks_the_gendered_meaning():
    """QA 1160: la tour is a tower, le tour a turn; the lookup keys keep them apart."""
    from app.content.lookup import lookup_slug

    assert dictionary.entry("tour", pos="noun", gender="f")["en"].startswith("tower")
    assert dictionary.entry("tour", pos="noun", gender="m")["en"].startswith("turn")
    assert (lookup_slug("la tour"), lookup_slug("le tour")) == ("tour__nf", "tour__nm")
    assert lookup_slug("le vélo") == lookup_slug("vélo")  # an article that changes nothing
    assert lookup_slug("le pas") == "pas__n"  # the noun, not the adverb


def test_accentless_typing_offers_the_other_words():
    """QA 1181: peche looked up as pêche still shows péché "sin"."""
    assert "péché" in [a["fr"] for a in dictionary.alternatives("peche", "pêche")]
    assert dictionary.alternatives("pêche", "pêche") == []  # typed accents are a choice
    assert dictionary.alternatives("maison", "maison") == []


# --- Spanish (es_gloss.tsv.gz, built by scripts/build_lexicon_es.py) -----------


def test_spanish_words_get_their_meaning_and_gender(spanish):
    assert dictionary.entry("casa") == {"fr": "casa", "en": "house", "pos": "noun", "gender": "f"}
    assert dictionary.entry("agua")["gender"] == "f"  # el agua is feminine
    assert dictionary.entry("comer")["en"].startswith("to eat")
    assert dictionary.entry("chien") is None  # never the French table


def test_spanish_two_meaning_words_get_both(spanish):
    assert dictionary.entry("banco")["en"] == "bank (financial institution), bench"
    assert dictionary.entry("muñeca")["en"] == "doll, wrist"


def test_spanish_typed_article_picks_the_gendered_meaning(spanish):
    assert dictionary.has_genders("capital")
    assert dictionary.entry("capital", pos="noun", gender="f")["en"] == "capital (city)"
    assert dictionary.entry("capital", pos="noun", gender="m")["en"] == "capital"
