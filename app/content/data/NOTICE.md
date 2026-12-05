# Third-party data

The tables in this directory are derived from three openly licensed sources: English
Wiktionary, Lexique 3 (French) and wordfreq (Spanish and German). Their data is all **CC BY-SA
4.0** (https://creativecommons.org/licenses/by-sa/4.0/), and the derived tables below
are shared under the same licence.

## fr_gloss.tsv.gz: English Wiktionary

Short English meanings of common French words, taken from the English Wiktionary
(https://en.wiktionary.org) through the kaikki.org extract
(https://kaikki.org/dictionary/French/). Wiktionary contributors hold the copyright of
the text.

**Changes made:** only current, neutral senses of words Lexique counts at least once per
million are kept; each is shortened to a translation of at most three words (long
definitions are cut or dropped), at most three translations per word and part of
speech, and a few high-frequency rows are corrected by hand. Rebuild with
`scripts/build_gloss_table.py`.

## fr_conj.tsv.gz: English Wiktionary

The present tense of common French verbs, from the conjugation tables of the English
Wiktionary through the same kaikki.org extract. **Changes made:** reduced to the six
present-indicative forms of verbs Lexique counts at least once per million, without
their reflexive pronouns; where Wiktionary lists variant spellings, the series Lexique
sees most often is kept. Rebuild with `scripts/build_conj_table.py`.

## fr_forms.tsv.gz, fr_gender.tsv: Lexique 3

Each spelling's usual part of speech, frequency (films and books, per million) and
noun gender, from Lexique 383 (http://www.lexique.org; New, Pallier, Brysbaert and
Ferrand). **Changes made:** reduced to one line per spelling, with a few gender rows
corrected by hand. Rebuild with `scripts/build_forms_table.py` and
`scripts/build_gender_table.py`.

## es_gloss.tsv.gz, es_conj.tsv.gz, es_gender.tsv: English Wiktionary

Short English meanings of common Spanish words, the present tense of Spanish verbs and
Spanish noun gender, from the English Wiktionary through the kaikki.org Spanish extract
(https://kaikki.org/dictionary/Spanish/). Wiktionary contributors hold the copyright of
the text (CC BY-SA 4.0). **Changes made:** as for French, but with wordfreq in place of
Lexique for frequency. Only current, standard (not regional or voseo) senses of words
seen at least once per million are kept, shortened to at most three translations of at
most three words. Verbs are reduced to their six present-indicative forms, and the
course's own verbs are always kept. A few high-frequency rows and genders are corrected
by hand. Rebuild with `scripts/build_lexicon_es.py`.

## es_forms.tsv.gz: English Wiktionary and wordfreq

Each Spanish spelling's usual part of speech, frequency, singular and adjective form
note. Part of speech, the plural -> singular link and the note come from the Wiktionary
entries above. Frequency (Zipf z, stored as 10**(z-3) per million) comes from wordfreq:

> Robyn Speer. (2022). rspeer/wordfreq: v3.0. Zenodo.
> https://doi.org/10.5281/zenodo.7199437

wordfreq's data is CC BY-SA 4.0 and its code is Apache-2.0
(https://github.com/rspeer/wordfreq). It is built from Google Books Ngrams, the Leeds
Internet Corpus, Wikipedia, ParaCrawl, OPUS OpenSubtitles 2018 and SUBTLEX (Brysbaert
et al.). wordfreq is used only at build time; the app does not ship it. **Changes
made:** reduced to one line per spelling. Rebuild with `scripts/build_lexicon_es.py`.

## de_gloss.tsv.gz, de_conj.tsv.gz, de_gender.tsv, de_ipa.tsv.gz: English Wiktionary

Short English meanings of common German words, the present tense of German verbs,
German noun gender (m, f, n) and the IPA of German words, from the English Wiktionary
through the kaikki.org German extract (https://kaikki.org/dictionary/German/).
Wiktionary contributors hold the copyright of the text (CC BY-SA 4.0). **Changes
made:** as for Spanish. Only current, Standard German (not Austrian, Swiss or regional)
senses of words seen at least once per million are kept, shortened to at most three
translations of at most three words, with a "sich" row for a verb's reflexive sense.
Keys are lowercase, since lookup lowercases (der Hund is "hund"). Verbs are reduced to
their six present-indicative forms, a separable verb's particle kept ("stehe auf").
de_ipa keeps one Standard German transcription per spelling, made broad (no slashes,
diacritics or secondary stress), and keeps the case, since Weg and weg differ. A few
high-frequency rows are corrected by hand. Rebuild with `scripts/build_lexicon_de.py`.

## de_forms.tsv.gz: English Wiktionary and wordfreq

Each German spelling's usual part of speech, frequency and singular, as for Spanish:
part of speech and the plural -> singular link from the Wiktionary entries above, and
frequency from wordfreq (cited above). **Changes made:** reduced to one lowercase line
per spelling. Rebuild with `scripts/build_lexicon_de.py`.

The app credits each language's sources in its footer: Wiktionary and Lexique for French,
and Wiktionary and wordfreq for Spanish and German.
