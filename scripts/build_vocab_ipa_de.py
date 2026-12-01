#!/usr/bin/env python3
"""Fill `ipa` (and `fem_ipa`) on every German vocab card.

German spelling is not regular enough for a rule transcriber alone (Weg /veːk/ but weg
/vɛk/, Käse /ˈkɛːzə/ but Kasse /ˈkasə/), so each word is resolved in this order:

  1. Wiktionary: the word's own IPA from app/content/data/de_ipa.tsv.gz (built with the
     other German tables by scripts/build_lexicon_de.py), spelled as on the card, then
     in the other case (a noun at the start of a phrase, an adverb capitalised).
  2. Compound: the word split into words the table has (Bahn + hof, Jahr + es + zeit),
     with a linking element (-s-, -es-, -n-, -en-, -e-, -er-) between them, an
     unstressed prefix (be-, ge-, er-, ver-, zer-, ent-, emp-) before one, or a
     separable prefix (an, auf, aus, ein, mit, …) before one. The first part keeps the
     stress; the others lose theirs.
  3. Rules: a rough spelling-to-sound transcription (below) for whatever is left. These
     words are printed as "unresolved" for a person to check.

A card's word is transcribed word by word (der Hund -> deːɐ hʊnt, sich waschen ->
zɪç ˈvaʃən): the article is looked up like any other word.

Notation — broad phonemic, Standard German (Germany), as the Spanish builder writes it:
  - no slashes (the UI wraps the IPA in /…/); one stress mark ˈ before the stressed
    syllable of a word of 2+ syllables, monosyllables unmarked, no secondary stress ˌ
  - length ː kept (it is phonemic: Staat / Stadt); r is ʁ, vocalised r is ɐ (Tür tyːɐ)
  - no glottal stop, aspiration, syllable dots or diacritics (aɪ, not aɪ̯; ts, not t͡s);
    a syllabic n̩ / l̩ / m̩ is written ən / əl / əm; g is the ASCII letter, as in Spanish

The rules (step 3): sch ʃ, initial sp/st ʃp/ʃt, ch x after a o u au else ç, -ig ɪç,
ng ŋ, nk ŋk, z/tz ts, v f, w v, qu kv, ß/ss s, s before a vowel z; ei/ai aɪ, eu/äu ɔʏ,
au aʊ, ie iː; a vowel is long when doubled, before h, before ß, or before one consonant
and a vowel, and short before two; e in an unstressed syllable is ə, unstressed final
-er is ɐ, r after a long vowel and before no vowel is ɐ; final b d g are p t k; stress
on the first syllable unless the word ends in -ieren, -ei, -ion or -tät.

    python scripts/build_vocab_ipa_de.py            # print every spelling -> ipa
    python scripts/build_vocab_ipa_de.py --write    # write ipa into content-de YAML
    python scripts/build_vocab_ipa_de.py --root tests/fixtures/content-de  # another bank
"""

from __future__ import annotations

import argparse
import functools
import gzip
import re
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # run as a plain script

from app.lang import get_pack  # noqa: E402

CONTENT_ROOT = get_pack("de").content_root
TABLE = Path(__file__).resolve().parent.parent / "app" / "content" / "data" / "de_ipa.tsv.gz"

# --- Wiktionary IPA, made broad ------------------------------------------------------

_DROP = re.compile("[/\\[\\]ʔʰ.ˌˑ̯̥̩̰̞̝̠̍̆͜͡‿ ]|\\([^)]*\\)")
_SYLLABIC = re.compile("([nlm])[̩̍]")
# one spelling for each sound, whichever an entry's editor chose
_SAME = [("ɡ", "g"), ("χ", "x"), ("ɔɪ", "ɔʏ"), ("ɔy", "ɔʏ"), ("ai", "aɪ"), ("ɾ", "ʁ")]
_SAME += [("r", "ʁ"), ("ʀ", "ʁ")]
_AU = re.compile("au(?!ʊ)")
_PLAIN_A = re.compile("ɑ(?!̃)")
_VOCALIC_R = re.compile("(ː|ə)ʁ(?![aeiouɛɪɔʊœʏøyəɐ])")  # Tür tyːɐ, Mutter ˈmʊtɐ
_FIRST = re.compile(r"[/\[][^/\]]+[/\]]|[^,~;]+")  # "/ˈlɔɪ.tə/ [ˈlɔe̠.tə]": the first


def broad(raw: str) -> str:
    """Wiktionary's IPA ("/ˈʃtʁaːsə/", "[ˈvɪsn̩]") in this builder's notation."""
    first = _FIRST.search(raw.strip())[0]
    first = _DROP.sub("", _SYLLABIC.sub(r"ə\1", first)).replace("ɐ̯", "ɐ")
    for a, b in _SAME:
        first = first.replace(a, b)
    first = _PLAIN_A.sub("a", _AU.sub("aʊ", first))
    first = _VOCALIC_R.sub(lambda m: "ːɐ" if m[1] == "ː" else "ɐ", first).strip()
    return first.replace("ˈ", "") if _syllables(first) < 2 else first


_NUCLEUS = re.compile("[aeiouɛɪɔʊœʏøyɑ]+(ːɐ?)?|[əɐ]")


def _syllables(ipa: str) -> int:
    """Vowel nuclei in `ipa`: aɪ and tyːɐ one each, geːən and ˈfɔʏɐ two."""
    return len(_NUCLEUS.findall(ipa))


@functools.cache
def table(path: Path = TABLE) -> dict[str, str]:
    """{spelling: broad IPA} from de_ipa.tsv.gz, case kept (Weg and weg differ)."""
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return dict(line.rstrip("\n").split("\t") for line in f)


@functools.cache
def _lower() -> dict[str, str]:
    """{lowercase spelling: IPA}, a capitalised (noun) spelling winning: compound parts
    are mostly nouns (Haus in Hausaufgabe)."""
    out: dict[str, str] = {}
    for word, ipa in sorted(table().items(), key=lambda kv: kv[0][:1].islower()):
        out.setdefault(word.lower(), ipa)
    return out


def known(word: str) -> str:
    """The table's IPA for `word` as spelled, else in the other case, else ""."""
    t = table()
    other = word[:1].swapcase() + word[1:]
    return t.get(word) or t.get(other) or ""


# --- compounds ---------------------------------------------------------------------

LINKS = {"": "", "s": "s", "es": "əs", "n": "n", "en": "ən", "e": "ə", "er": "ɐ"}
UNSTRESSED_PREFIXES = {
    "be": "bə",
    "ge": "gə",
    "er": "ɛɐ",
    "ver": "fɛɐ",
    "zer": "tsɛɐ",
    "ent": "ɛnt",
    "emp": "ɛmp",
}
SEPARABLE = ("ab", "an", "auf", "aus", "bei", "ein", "mit", "nach", "vor", "zu", "weg", "zurück")
_VOICED = {"p": "b", "t": "d", "k": "g"}
MIN_PART = 3  # a compound part shorter than this is no word (bar the prefixes above)


def _stressed(ipa: str) -> str:
    """`ipa` with its stress mark at the start: a monosyllable gets one in a compound."""
    return ipa if "ˈ" in ipa else "ˈ" + ipa


def _join(head: str, head_ipa: str, link: str, tail_ipa: str) -> str:
    """Head + link + tail, the tail unstressed. A head's final p/t/k devoiced from b/d/g
    is voiced again before a vowel (Hund + e: hʊndə); its final ɐ from r is ʁ."""
    link_ipa = LINKS[link]
    if link_ipa[:1] in ("ə", "ɐ"):
        if head[-1:] in "bdg" and head_ipa[-1:] in _VOICED:
            head_ipa = head_ipa[:-1] + _VOICED[head_ipa[-1]]
        if head_ipa.endswith("ɐ") and head.endswith("r"):
            head_ipa = head_ipa[:-1] + "ʁ"
    return _stressed(head_ipa) + link_ipa + tail_ipa.replace("ˈ", "")


@functools.cache
def compound(word: str) -> str:
    """IPA of `word` (lowercase) built from known parts, "" when it doesn't split."""
    lower = _lower()
    for prefix, ipa in UNSTRESSED_PREFIXES.items():
        rest = word[len(prefix) :]
        if word.startswith(prefix) and len(rest) >= MIN_PART and (tail := lower.get(rest)):
            return ipa + _stressed(tail)
    for cut in range(len(word) - MIN_PART, 1, -1):  # the longest head first
        head, rest = word[:cut], word[cut:]
        head_ipa = lower.get(head) if cut >= MIN_PART or head in SEPARABLE else None
        if not head_ipa:
            continue
        for link in sorted(LINKS, key=len, reverse=True):
            tail = rest[len(link) :]
            if rest.startswith(link) and len(tail) >= MIN_PART:
                if tail_ipa := lower.get(tail) or compound(tail):
                    return _join(head, head_ipa, link, tail_ipa)
    return ""


# --- spelling rules ------------------------------------------------------------------

_SHORT = {"a": "a", "e": "ɛ", "i": "ɪ", "o": "ɔ", "u": "ʊ", "ä": "ɛ", "ö": "œ", "ü": "ʏ", "y": "ʏ"}
_LONG = {"a": "aː", "e": "eː", "i": "iː", "o": "oː", "u": "uː", "ä": "ɛː", "ö": "øː", "ü": "yː"}
_LONG["y"] = "yː"
_DIPHTHONGS = {"ei": "aɪ", "ai": "aɪ", "ey": "aɪ", "ay": "aɪ", "eu": "ɔʏ", "äu": "ɔʏ", "au": "aʊ"}
_DIPHTHONGS |= {"ie": "iː", "aa": "aː", "ee": "eː", "oo": "oː"}
# Consonant spellings, longest first; the count is how many consonants they weigh when
# deciding a vowel's length (ss, ck, tz close a syllable like two letters).
_CONSONANTS = [
    ("tsch", "tʃ", 2),
    ("sch", "ʃ", 2),
    ("chs", "ks", 2),
    ("ch", "ç", 1),
    ("ck", "k", 2),
    ("ph", "f", 1),
    ("th", "t", 1),
    ("qu", "kv", 2),
    ("ng", "ŋ", 2),
    ("nk", "ŋk", 2),
    ("pf", "pf", 2),
    ("tz", "ts", 2),
    ("dt", "t", 2),
    ("ss", "s", 2),
    ("ß", "s", 0),  # after a long vowel (Straße, Fuß)
    ("x", "ks", 2),
    ("z", "ts", 1),
    ("v", "f", 1),
    ("w", "v", 1),
    ("c", "k", 1),
]
_VOWEL_LETTERS = set("aeiouäöüy")
_STRESSED_ENDINGS = ("ieren", "ei", "ion", "tät")
_ONSETS = {"ʁ", "l", "j"}  # second consonant of a two-consonant onset (tʁ, bl, tsj)


def _tokens(w: str) -> list[list]:
    """[kind, sound, weight, letters]: kind "V" (vowel; sound None = length undecided,
    letters its spelling), "C" (consonant) or "H" (a lengthening h)."""
    out: list[list] = []
    i = 0
    while i < len(w):
        rest = w[i:]
        if dip := next((d for d in _DIPHTHONGS if rest.startswith(d)), None):
            out.append(["V", _DIPHTHONGS[dip], 0, dip])
            i += 2
            continue
        c = w[i]
        if c in _VOWEL_LETTERS:
            out.append(["V", None, 0, c])
            i += 1
            continue
        if rest == "tion":  # Information -tsjoːn
            out += [
                ["C", "ts", 1, "t"],
                ["C", "j", 0, "i"],
                ["V", "oː", 0, "o"],
                ["C", "n", 1, "n"],
            ]
            break
        if rest == "tät":  # Universität -tɛːt
            out += [["C", "t", 1, "t"], ["V", "ɛː", 0, "ä"], ["C", "t", 1, "t"]]
            break
        if c == "h" and out and out[-1][0] == "V":  # Kuh, gehen: a silent h
            out.append(["H", "", 0, "h"])
            i += 1
            continue
        if i == 0 and rest[:2] in ("sp", "st"):
            out.append(["C", "ʃ", 1, "s"])
            i += 1
            continue
        spelled = next(((g, s, n) for g, s, n in _CONSONANTS if rest.startswith(g)), None)
        if not spelled and c not in _VOWEL_LETTERS and rest[1:2] == c and c != "s":
            spelled = (c + c, "ʁ" if c == "r" else c, 2)  # a double letter: Bett, Sonne
        if spelled:
            g, sound, weight = spelled
            if g == "ch" and out and out[-1][3] in ("a", "o", "u", "au"):
                sound = "x"
            out.append(["C", sound, weight, g])
            i += len(g)
            continue
        if c == "s":
            out.append(["C", "z" if rest[1:2] in _VOWEL_LETTERS else "s", 1, "s"])
        elif c == "r":
            out.append(["C", "ʁ", 1, "r"])
        elif c.isalpha():
            out.append(["C", c, 1, c])
        i += 1
    return out


def _stress_vowel(tokens: list[list], w: str) -> int:
    """Index (among vowels) of the stressed one."""
    count = sum(t[0] == "V" for t in tokens)
    if w.endswith(("ieren",)):
        return count - 2
    if w.endswith(_STRESSED_ENDINGS):
        return count - 1
    return 0


def rules(word: str) -> str:
    """A rough transcription of one word from its spelling (step 3)."""
    w = word.lower()
    toks = _tokens(w)
    vowels = [k for k, t in enumerate(toks) if t[0] == "V"]
    if not vowels:
        return "".join(t[1] for t in toks)
    stressed = vowels[_stress_vowel(toks, w)]
    for k in vowels:
        t = toks[k]
        if t[1] is not None:
            continue
        after = toks[k + 1 :]
        weight = 0
        for a in after:
            if a[0] != "C":
                break
            weight += a[2] or 0
        lengthened = after[:1] and after[0][0] == "H" or (after[:1] and after[0][3] == "ß")
        final = not any(a[0] == "V" for a in after)
        if k != stressed and t[3] == "e":
            t[1] = "ə"
        elif k < stressed and weight <= 1:
            t[1] = _LONG[t[3]].rstrip("ː")  # open and before the stress: Polizei poli-
        elif lengthened or (weight == 1 and not final) or (not after):
            t[1] = _LONG[t[3]] if k == stressed or not after else _SHORT[t[3]]
        elif weight == 1 and final and len(vowels) == 1 and word[:1].isupper():
            t[1] = _LONG[t[3]]  # a noun's one closed syllable: Tag, Weg
        else:
            t[1] = _SHORT[t[3]]
    sounds = []
    for k, t in enumerate(toks):
        nxt = toks[k + 1] if k + 1 < len(toks) else None
        prev = next((x for x in reversed(sounds) if x), "")
        s = t[1]
        if t[0] == "C" and s == "ʁ" and (nxt is None or nxt[0] != "V") and prev:
            # unstressed -er is ɐ; r after a long vowel is ɐ
            if prev == "ə":
                sounds[-1] = "ɐ"
                continue
            if prev.endswith("ː"):
                s = "ɐ"
        coda = nxt is None or (nxt[0] == "C" and prev and nxt[1] not in _ONSETS)
        if t[0] == "C" and t[3] in "bdg" and coda:
            s = {"b": "p", "d": "t", "g": "k"}[t[3]]
            if t[3] == "g" and nxt is None and prev == "ɪ":
                s = "ç"  # -ig
        if t[0] == "V" and k == stressed and len(vowels) > 1:
            onset = len(sounds)
            while onset and sounds[onset - 1] and sounds[onset - 1][0] not in "aeiouɛɪɔʊœʏøyəɐ":
                onset -= 1
            # one onset consonant, or two when the second is r / l (Straße, Problem)
            cons = len(sounds) - onset
            keep = 2 if cons >= 2 and sounds[-1] in _ONSETS else min(cons, 1)
            if onset == 0:
                keep = cons
            sounds.insert(len(sounds) - keep, "ˈ")
        sounds.append(s)
    return "".join(sounds)


# --- a card's word -------------------------------------------------------------------

# Hand-checked IPA for course words Wiktionary's table lacks (or garbles) and the rules get wrong
# (foreign stress: Italien, Reservierung; -ien as /iən/; feminines in -in whose
# masculine stress the rules can't see). A word here counts as checked, not "rules".
CHECKED = {
    "Friseurin": "fʁiˈzøːʁɪn",
    "Briefträgerin": "ˈbʁiːftʁɛːgəʁɪn",
    "Elektrikerin": "eˈlɛktʁɪkəʁɪn",
    "Kassiererin": "kaˈsiːʁəʁɪn",
    "Musikerin": "ˈmuːzikəʁɪn",
    "Verkäuferin": "fɛɐˈkɔʏfəʁɪn",
    "Ärztin": "ˈɛːɐtstɪn",
    "Kanada": "ˈkanada",
    "Österreich": "ˈøːstəʁaɪç",
    "Belgien": "ˈbɛlgiən",
    "Marokko": "maˈʁɔko",
    "USA": "uːʔɛsˈʔaː",
    "Mexiko": "ˈmɛksiko",
    "Brasilien": "bʁaˈziːliən",
    "China": "ˈçiːna",
    "Indien": "ˈɪndiən",
    "Spanien": "ˈʃpaːniən",
    "Italien": "iˈtaːliən",
    "Reservierung": "ʁezɛʁˈviːʁʊŋ",
    # A2, and Wiktionary rows that come through garbled
    "Cousin": "kuˈzɛ̃ː",
    "nehmen": "ˈneːmən",
    "sagen": "ˈzaːgən",
    "Süden": "ˈzyːdən",
    "vierzehn": "ˈfɪʁtseːn",
    "Büro": "byˈʁoː",
    "Sport": "ʃpɔʁt",
    "Fahrrad": "ˈfaːɐʁaːt",
    "bringen": "ˈbʁɪŋən",
    "merken": "ˈmɛʁkən",
    "einsteigen": "ˈaɪnʃtaɪgən",
    "aussteigen": "ˈaʊsʃtaɪgən",
    "folgen": "ˈfɔlgən",
    "hinzufügen": "hɪnˈtsuːfyːgən",
    "bedanken": "bəˈdaŋkən",
    "Sorgen": "ˈzɔʁgən",
    "durchfallen": "ˈdʊʁçfalən",
    "malen": "ˈmaːlən",
    "fallen": "ˈfalən",
    "Flughafen": "ˈfluːkhaːfən",
    "zurückgeben": "tsuˈʁʏkgeːbən",
    "Lebenslauf": "ˈleːbənslaʊf",
    "so": "zoː",
    "Firma": "ˈfɪʁma",
    "Steuer": "ˈʃtɔʏɐ",
    "stehlen": "ˈʃteːlən",
    "Schwimmen": "ˈʃvɪmən",
    "tanzen": "ˈtantsən",
    "Kirche": "ˈkɪʁçə",
    "Mensa": "ˈmɛnza",
    "Karriere": "kaˈʁjeːʁə",
    "Erntedankfest": "ˈɛʁntədaŋkfɛst",
    "Mailbox": "ˈmeːlbɔks",
    "Dekoration": "dekoʁaˈtsjoːn",
    "gelangweilt": "gəˈlaŋvaɪlt",
    "Tablette": "taˈblɛtə",
    "SMS": "ɛsʔɛmˈʔɛs",
    "Adresse": "aˈdʁɛsə",
    "Abschleppdienst": "ˈapʃlɛpdiːnst",
    "reservieren": "ʁezɛʁˈviːʁən",
    "Trainerin": "ˈtʁɛːnəʁɪn",
    "E-Mail": "ˈiːmeːl",
    "U-Bahn": "ˈuːbaːn",
    "S-Bahn": "ˈɛsbaːn",
    "Fahrplan": "ˈfaːɐplaːn",
    "Lenkrad": "ˈlɛŋkʁaːt",
    # B1: loans, prefix stress, -in feminines, and garbled rows
    "Entlassung": "ɛntˈlasʊŋ",
    "Freiberufler": "ˈfʁaɪbəʁuːflɐ",
    "Freiberuflerin": "ˈfʁaɪbəʁuːfləʁɪn",
    "Mentoring": "ˈmɛntəʁɪŋ",
    "Einarbeitung": "ˈaɪnʔaʁbaɪtʊŋ",
    "Überstunden": "ˈyːbɐʃtʊndən",
    "Zusatzleistungen": "ˈtsuːzatslaɪstʊŋən",
    "trennen": "ˈtʁɛnən",
    "Nachbar": "ˈnaxbaːɐ",
    "Nachbarin": "ˈnaxbaːʁɪn",
    "Lernprozess": "ˈlɛʁnpʁotsɛs",
    "Dozentin": "doˈtsɛntɪn",
    "Selbstständigkeit": "ˈzɛlpstʃtɛndɪçkaɪt",
    "Integration": "ɪntegʁaˈtsjoːn",
    "Formular": "fɔʁmuˈlaːɐ",
    "Asylbewerberin": "aˈzyːlbəvɛʁbəʁɪn",
    "biometrische": "bioˈmeːtʁɪʃə",
    "Anerkennung": "ˈanʔɛɐkɛnʊŋ",
    "Kalorie": "kaloˈʁiː",
    "Ballaststoffe": "ˈbalastʃtɔfə",
    "Rückverfolgbarkeit": "ˈʁʏkfɛɐfɔlkbaːɐkaɪt",
    "tiefgekühlt": "ˈtiːfgəkyːlt",
    "verarbeitet": "fɛɐˈʔaʁbaɪtət",
    "Ersparnisse": "ɛɐˈʃpaːɐnɪsə",
    "Rückerstattung": "ˈʁʏkʔɛɐʃtatʊŋ",
    "Verbraucherin": "fɛɐˈbʁaʊxəʁɪn",
    "Dispokredit": "ˈdɪspokʁediːt",
    "Darlehen": "ˈdaːɐleːən",
    "Insolvenz": "ɪnzɔlˈvɛnts",
    "Kreditwürdigkeit": "kʁeˈdiːtvʏʁdɪçkaɪt",
    "Steuerrückzahlung": "ˈʃtɔʏɐʁʏktsaːlʊŋ",
    "Diagnose": "diaˈgnoːzə",
    "Antibiotikum": "antiˈbjoːtikʊm",
    "Nachsorge": "ˈnaːxzɔʁgə",
    "akut": "aˈkuːt",
    "ansteckend": "ˈanʃtɛkənt",
    "Dosierung": "doˈziːʁʊŋ",
    "Anstrengung": "ˈanʃtʁɛŋʊŋ",
    "Vitalität": "vitaliˈtɛːt",
    "Motivation": "motivaˈtsjoːn",
    "Journalist": "ʒʊʁnaˈlɪst",
    "soziale": "zoˈtsjaːlə",
    "Debatte": "deˈbatə",
    "Atelier": "atəˈljeː",
    "Sängerin": "ˈzɛŋəʁɪn",
    "Shuttlebus": "ˈʃatl̩bʊs",
    "Monatsticket": "ˈmoːnatstɪkət",
    "elektrisch": "eˈlɛktʁɪʃ",
    "Kfz-Versicherung": "kaːʔɛfˈtsɛtfɛɐzɪçəʁʊŋ",
    "Carsharing": "ˈkaːɐʃɛːʁɪŋ",
    "Kompromiss": "kɔmpʁoˈmɪs",
    "Zertifikat": "tsɛʁtifiˈkaːt",
    "Notarin": "noˈtaːʁɪn",
    "WLAN": "ˈveːlaːn",
    "Einstellungen": "ˈaɪnʃtɛlʊŋən",
    "installieren": "ɪnstaˈliːʁən",
    "Boarding": "ˈbɔːɐdɪŋ",
    "Stornierung": "ʃtɔʁˈniːʁʊŋ",
    "Recycling": "ʁiˈsaɪklɪŋ",
    "verringern": "fɛɐˈʁɪŋɐn",
    "ausbauen": "ˈaʊsbaʊən",
    "wiedersehen": "ˈviːdɐzeːən",
    "Maklerin": "ˈmaːkləʁɪn",
    "Abstellraum": "ˈapʃtɛlʁaʊm",
    "Mieterverein": "ˈmiːtɐfɛɐʔaɪn",
    # B2: Latin/French stress (-ion, -ismus, -ierung), loans, -in feminines, prefix stress
    "Personalgewinnung": "pɛʁzoˈnaːlgəvɪnʊŋ",
    "Qualifikation": "kvalifikaˈtsjoːn",
    "körperliche": "ˈkœʁpɐlɪçə",
    "Weiterqualifizierung": "ˈvaɪtɐkvalifitsiːʁʊŋ",
    "Fehlzeiten": "ˈfeːltsaɪtən",
    "berufliche": "bəˈʁuːflɪçə",
    "Vereinbarkeit": "fɛɐˈaɪnbaːɐkaɪt",
    "gläserne": "ˈglɛːzɐnə",
    "Fluktuation": "flʊktuaˈtsjoːn",
    "Schulabbruch": "ˈʃuːlapbʁʊx",
    "duale": "duˈaːlə",
    "Betreuung": "bəˈtʁɔʏʊŋ",
    "Berufsberatung": "bəˈʁuːfsbəʁaːtʊŋ",
    "Know-how": "noːˈhaʊ",
    "Autodidaktin": "aʊtodiˈdaktɪn",
    "Finanzierung": "finanˈtsiːʁʊŋ",
    "maschinelle": "maʃiˈnɛlə",
    "Anonymisierung": "anonymiˈziːʁʊŋ",
    "digitale": "digiˈtaːlə",
    "geplante": "gəˈplantə",
    "Interoperabilität": "ɪntɐopəʁabiliˈtɛːt",
    "Open-Source-Software": "ˈoːpənsɔːɐssɔftvɛːɐ",
    "ständige": "ˈʃtɛndɪgə",
    "Erreichbarkeit": "ɛɐˈʁaɪçbaːɐkaɪt",
    "Cloud-Computing": "ˈklaʊtkɔmpjuːtɪŋ",
    "Datenauswertung": "ˈdaːtənaʊsveːɐtʊŋ",
    "Transparenz": "tʁanspaˈʁɛnts",
    "Wachsamkeit": "ˈvaxzaːmkaɪt",
    "Kolonialisierung": "kolonialiˈziːʁʊŋ",
    "Entkolonialisierung": "ɛntkolonialiˈziːʁʊŋ",
    "Eroberung": "ɛɐˈoːbəʁʊŋ",
    "Geschichtsbild": "gəˈʃɪçtsbɪlt",
    "Ureinwohnerin": "ˈuːɐaɪnvoːnəʁɪn",
    "Manipulation": "manipulaˈtsjoːn",
    "öffentliche": "ˈœfəntlɪçə",
    "Influencerin": "ˈɪnfluənsəʁɪn",
    "Diskriminierung": "dɪskʁimiˈniːʁʊŋ",
    "Ausgrenzung": "ˈaʊsgʁɛntsʊŋ",
    "gemeinnützige": "gəˈmaɪnnʏtsɪgə",
    "bezahlbare": "bəˈtsaːlbaːʁə",
    "Individualismus": "ɪndividuaˈlɪsmʊs",
    "Früherkennung": "ˈfʁyːɐɛɐkɛnʊŋ",
    "Alterung": "ˈaltəʁʊŋ",
    "psychische": "ˈpsyːçɪʃə",
    "hausärztliche": "ˈhaʊsɛːɐtstlɪçə",
    "häusliche": "ˈhɔʏslɪçə",
    "chronische": "ˈkʁoːnɪʃə",
    "Abonnent": "aboˈnɛnt",
    "Abonnentin": "aboˈnɛntɪn",
    "Viralität": "viʁaliˈtɛːt",
    "Polarisierung": "polaʁiˈziːʁʊŋ",
    "Straflosigkeit": "ˈʃtʁaːfloːzɪçkaɪt",
    "Resozialisierung": "ʁezotsialiˈziːʁʊŋ",
    "Revision": "ʁeviˈzjoːn",
    "Legitimität": "legitimiˈtɛːt",
    "CO2-Fußabdruck": "tseːoːˈtsvaɪfuːsapdʁʊk",
    "erneuerbaren": "ɛɐˈnɔʏɐbaːʁən",
    "Pestizid": "pɛstiˈtsiːt",
    "Ressourcenschonung": "ʁeˈsʊʁsənʃoːnʊŋ",
    "Verursacherin": "fɛɐˈuːɐzaxəʁɪn",
    "Kompostierung": "kɔmpɔsˈtiːʁʊŋ",
    "Aufforstung": "ˈaʊffɔʁstʊŋ",
    "fossile": "fɔˈsiːlə",
    "Mülldeponie": "ˈmʏldeponiː",
    "Permafrost": "ˈpɛʁmafʁɔst",
    "Vernissage": "vɛʁniˈsaːʒə",
    "Festspiele": "ˈfɛstʃpiːlə",
    "Inszenierung": "ɪnstseˈniːʁʊŋ",
    "Mäzenatentum": "mɛtseˈnaːtəntuːm",
    "Dünger": "ˈdʏŋɐ",
    "Erzeugerin": "ɛɐˈtsɔʏgəʁɪn",
    "Asyl": "aˈzyːl",
    "Exodus": "ˈɛksodʊs",
    "Braindrain": "ˈbʁeːndʁeːn",
    "Akkulturation": "akʊltuʁaˈtsjoːn",
    "Entwurzelung": "ɛntˈvʊʁtsəlʊŋ",
    "Migrationsbewegung": "migʁaˈtsjoːnsbəveːgʊŋ",
    "Rückführung": "ˈʁʏkfyːʁʊŋ",
    "Sprachförderung": "ˈʃpʁaːxfœʁdəʁʊŋ",
    "Abgeordnete": "ˈapgəɔʁdnətə",
    "Stimmenthaltung": "ˈʃtɪmɛnthaltʊŋ",
    "Föderalismus": "fødeʁaˈlɪsmʊs",
    "Populismus": "popuˈlɪsmʊs",
    "Burn-out": "ˈbœːɐnaʊt",
    "Resilienz": "ʁeziˈliɛnts",
    "Empathie": "ɛmpaˈtiː",
    "Wahrnehmung": "ˈvaːɐneːmʊŋ",
    "Bewältigung": "bəˈvɛltɪgʊŋ",
    "Stadtplanung": "ˈʃtatplaːnʊŋ",
    "Umland": "ˈʊmlant",
    "Infrastruktur": "ˈɪnfʁaʃtʁʊktuːɐ",
    "Sanierung": "zaˈniːʁʊŋ",
    "Aktionärin": "aktsjoˈnɛːʁɪn",
    "Start-up": "ˈstaːɐtap",
    "Compliance": "kɔmˈplaɪəns",
    "Umstrukturierung": "ˈʊmʃtʁʊktuʁiːʁʊŋ",
    "Positionierung": "pozitsjoˈniːʁʊŋ",
    "empfiehlt": "ɛmˈpfiːlt",
    "infrage": "ɪnˈfʁaːgə",
    "Globalisierung": "globaliˈziːʁʊŋ",
    "prekäre": "pʁeˈkɛːʁə",
    "Spekulation": "ʃpekulaˈtsjoːn",
    "Subvention": "zʊpvɛnˈtsjoːn",
    "wirtschaftlich": "ˈvɪʁtʃaftlɪç",
    "künstliche": "ˈkʏnstlɪçə",
    "Digitalisierung": "digitaliˈziːʁʊŋ",
    "Innovation": "ɪnovaˈtsjoːn",
    "vernetzte": "fɛɐˈnɛtstə",
    "Cybersicherheit": "ˈsaɪbɐzɪçɐhaɪt",
    "Robotik": "ʁoˈboːtɪk",
    # B2 compounds the splitter stresses or joins wrongly
    "Subunternehmer": "ˈzʊpʊntɐneːmɐ",
    "Subunternehmerin": "ˈzʊpʊntɐneːməʁɪn",
    "Redaktion": "ʁedakˈtsjoːn",
    "Korruption": "kɔʁʊpˈtsjoːn",
    "Inhaltsmoderation": "ˈɪnhaltsmodəʁatsjoːn",
    "Sensationsgier": "zɛnzaˈtsjoːnsgiːɐ",
    "Herkunftsregion": "ˈheːɐkʊnftsʁegjoːn",
    "Aktivismus": "aktiˈvɪsmʊs",
    "Extremismus": "ɛkstʁeˈmɪsmʊs",
    "Säkularismus": "zɛkulaˈʁɪsmʊs",
    "Kulturschaffende": "kʊlˈtuːɐʃafəndə",
    "kulturelle": "kʊltuˈʁɛlə",
    "Nachbarschaftshilfe": "ˈnaxbaːɐʃaftshɪlfə",
    "Durchmischung": "ˈdʊʁçmɪʃʊŋ",
    "Warteliste": "ˈvaʁtəlɪstə",
    "Artensterben": "ˈaʁtənʃtɛʁbən",
    "Datensatz": "ˈdaːtənzats",
    # B2 Wiktionary rows that come through garbled (stress missing or doubled, syllabic ŋ)
    "Gedenken": "gəˈdɛŋkən",
    "Erinnerungskultur": "ɛɐˈʁɪnəʁʊŋskʊltuːɐ",
    "Engagement": "ãgaʒəˈmãː",
    "Zusammenhalt": "tsuˈzamənhalt",
    "Filterblase": "ˈfɪltɐblaːzə",
    "Wasserkraft": "ˈvasɐkʁaft",
    "Ansteckung": "ˈanʃtɛkʊŋ",
    "Unternehmensführung": "ʊntɐˈneːmənsfyːʁʊŋ",
    "beitragen": "ˈbaɪtʁaːgən",
    "führen": "ˈfyːʁən",
    "zusammenfassen": "tsuˈzamənfasən",
    "befürworten": "bəˈfyːɐvɔʁtən",
    "billigen": "ˈbɪlɪgən",
    "Ungleichheit": "ˈʊnglaɪçhaɪt",
    "Überschuldung": "yːbɐˈʃʊldʊŋ",
    "verzichten": "fɛɐˈtsɪçtən",
}


def word_ipa(word: str) -> tuple[str, str]:
    """(IPA, how it was found: "wiktionary" | "compound" | "rules") for one word."""
    word = word.strip(".,;:!?()\"'")
    if not word:
        return "", "wiktionary"
    if ipa := CHECKED.get(word):  # hand-checked wins over a garbled Wiktionary row
        return ipa, "checked"
    if ipa := known(word):
        return ipa, "wiktionary"
    if ipa := compound(word.lower()):
        return ipa, "compound"
    return rules(word), "rules"


def resolve(text: str) -> tuple[str, list[str]]:
    """(IPA of a headword or phrase, the words in it only the rules could transcribe)."""
    parts = [(w, *word_ipa(w)) for w in re.split(r"[\s/]+", text) if w.strip("-")]
    return " ".join(ipa for _, ipa, _ in parts if ipa), [w for w, _, how in parts if how == "rules"]


def ipa(text: str) -> str:
    return resolve(text)[0]


def bank(root: Path = CONTENT_ROOT) -> list[tuple[Path, dict]]:
    return [
        (f, card)
        for f in sorted(root.glob("*/vocab/*.yaml"))
        for card in yaml.safe_load(f.read_text(encoding="utf-8")) or []
    ]


def _scalar(value: str) -> str:
    """The value as a YAML scalar, quoted only when it would not read back as itself."""
    return value if yaml.safe_load(f"k: {value}")["k"] == value else f'"{value}"'


def write(root: Path = CONTENT_ROOT) -> int:
    """Insert or replace `ipa:` after each card's `de:` line (`fem_ipa:` after `fem:`),
    keeping every file's own layout. Returns the number of files changed."""
    changed = 0
    for f in sorted({f for f, _ in bank(root)}):
        old = f.read_text(encoding="utf-8")
        out = []
        for ln in old.splitlines():
            if re.match(r"\s+(fem_)?ipa:", ln):
                continue
            out.append(ln)
            if m := re.match(r"(\s+)(de|fem):\s*(.+)$", ln):
                field = "ipa" if m.group(2) == "de" else "fem_ipa"
                spelled = yaml.safe_load(m.group(3))
                out.append(f"{m.group(1)}{field}: {_scalar(ipa(str(spelled)))}")
        text = "\n".join(out) + "\n"
        if text != old:
            f.write_text(text, encoding="utf-8")
            changed += 1
    return changed


def report(root: Path = CONTENT_ROOT) -> dict[str, int]:
    """Print every spelling -> IPA, then the words only the rules could transcribe, to
    stderr. Returns how many words each step resolved."""
    counts = {"wiktionary": 0, "checked": 0, "compound": 0, "rules": 0}
    unresolved: list[str] = []
    for _, card in bank(root):
        for field in ("de", "fem"):
            if not card.get(field):
                continue
            text = str(card[field])
            print(f"{text}\t{ipa(text)}")
            for w in re.split(r"[\s/]+", text):
                if w.strip("-.,;:!?()\"'"):
                    counts[word_ipa(w)[1]] += 1
            unresolved += resolve(text)[1]
    for w in dict.fromkeys(unresolved):
        print(f"unresolved (rules only, check): {w}\t{rules(w)}", file=sys.stderr)
    total = sum(counts.values())
    print(f"{total} words: " + ", ".join(f"{k} {v}" for k, v in counts.items()), file=sys.stderr)
    return counts


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--write", action="store_true", help="write ipa into the YAML")
    ap.add_argument("--root", type=Path, default=CONTENT_ROOT, help="content tree (content-de)")
    args = ap.parse_args()
    if args.write:
        print(f"wrote {write(args.root)} files", file=sys.stderr)
    report(args.root)


if __name__ == "__main__":
    main()
