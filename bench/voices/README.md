# German voice tests — 2026-11-30

Same method as the Spanish tests below (Whisper `small`, CPU int8, is the listener),
run with `BENCH_LANG=de`: `compare_voices.py` on its 10 German lines + 2 lines of
isolated words, `word_voices.py` on `words-de.txt` (80 common words, nouns with
their article, as My deck plays them; no German course existed yet).

| voice | sentences | 10 words in 2 lines | 80 isolated words | real-time factor (M-series CPU) |
|---|---|---|---|---|
| **de_DE-thorsten-medium** (deployed) | 0.949 | **1.00** | **68/80** | 0.042 |
| de_DE-thorsten-high | 0.973 | 1.00 | 52/80 | 0.280 |
| de_DE-pavoque-low | 0.989 | 0.50 | — | 0.021 |
| de_DE-karlsson-low | 0.962 | 0.60 | — | 0.031 |
| de_DE-kerstin-low | 0.955 | 0.10 | 22/80 | 0.025 |
| de_DE-ramona-low | 0.904 | 0.10 | — | 0.025 |

thorsten-medium's sentence misses are numerals Whisper writes as digits ("halb 10",
"8 Uhr") and Schirm→"Scher"; real word errors are rarer than thorsten-high's
(Kopfschmerzen→"Kopfschwärzen"). The low voices garble isolated words
(Schlüssel→"Schossel", Urlaub→"Blulob"; kerstin heard 22/80), so the rest were
not run on the 80 words.

### Recommendation
**thorsten-medium for both** sentences and words (`piper_voice` =
`piper_word_voice`): it hears best on isolated words, unlike French and Spanish
there is no clearer word voice to split off, and it costs no extra image size.
thorsten-high is 7× slower to synthesize and worse on words. A native listen is
still owed.

Reproduce (voices from `https://huggingface.co/rhasspy/piper-voices/…/de/de_DE/`):
```sh
BENCH_LANG=de ESPEAK_DATA_PATH=~/.cache/esd piperenv/bin/python bench/voices/compare_voices.py <voices_dir> <out_dir>
BENCH_LANG=de ESPEAK_DATA_PATH=~/.cache/esd piperenv/bin/python bench/voices/word_voices.py bench/voices/words-de.txt <voice.onnx>...
```

# Spanish voice + STT tests — 2026-11-29

How intelligible each candidate Piper Spanish voice is to the deployed STT
(faster-whisper `small`, CPU int8), and how well that STT hears Spanish learners.
Machine-scored: Whisper is the listener, so this measures *intelligibility*, not
naturalness. A native-speaker listen is still owed (the wavs regenerate in minutes).

## Results

### Sentences (`compare_voices.py`, 10 course-style lines)
Word recall of the transcript against the input, accents ignored.

| voice | sentences | 10 words in 2 lines | real-time factor (M-series CPU) | data licence |
|---|---|---|---|---|
| **es_ES-davefx-medium** (deployed) | **0.942** | 0.80 | 0.027 | CC0 |
| es_ES-sharvard-medium | 0.940 | **1.00** | 0.026 | CC BY 3.0 |
| es_MX-ald-medium | 0.923 | 1.00 | 0.025 | Unlicense |
| es_ES-carlfm-x_low | 0.915 | 0.70 | 0.015 | public domain |
| es_MX-claude-high | 0.906 | 0.80 | 0.025 | Apache-2.0 |
| es_AR-daniela-high | 0.848 | 0.40 | 0.185 | CC BY-SA 4.0 |

Every voice loses ~0.1 on lines with numbers: Whisper writes "cinco" as "5". Real
errors by voice (from `sentences-report.json`):
- davefx: salgo→salvo, "llovía" dropped, reunión→remión.
- sharvard: quisiera→"si hiciera", le→les.
- daniela: garbles the first line ("por la Mecha Monusila") — out.

### Isolated words (`word_voices.py`, 80 random course words, one per clip, as My deck plays them)

| voice | heard exactly |
|---|---|
| es_ES-sharvard-medium | **59/80** |
| es_ES-davefx-medium (deployed) | 52/80 |
| es_MX-ald-medium | 28/80 |

13 words fail with both Spain voices (hola, Chile, girar, ganar, treinta→"30"…):
on sub-second clips Whisper `small` hallucinates ("¡Suscríbete!", "Muchas gracias
por ver este video") — a listener limit, not the voice. ald suffers most from it.

### Recommendation
Keep **davefx** for sentences (Speaking replies, listening audio). Use
**sharvard** as the Spanish **word voice** (`piper_word_voice`), the same split
French already makes (upmc sentences, siwis words). Cost: +76 MB in the shared image.
sharvard has two speakers; these runs used the default (speaker 0).

### STT on Spanish learner speech (`tests/test_speech_integration.py`)
`small` hears Spanish better than French: the B2 subjunctive line
("Si hubiera sabido que la reunión se cancelaba…") comes back verbatim, where the
French B2 fixture garbles. Slips: banco→"Baco" (A1), estudié→"estuve" (B1),
accents sometimes dropped (Lucía→"Lucia"). Broken grammar is kept, not fixed
("Yo ir a la tienda ayer y yo a comprar el pan"). English speech forced to `es` is
silently *translated* ("Me gustaría participar en la conversación hoy"), as in French.

## Reproduce
```sh
uv venv -p 3.12 piperenv && uv pip install --python piperenv/bin/python piper-tts faster-whisper av==18.0.0
# voices: https://huggingface.co/rhasspy/piper-voices (es/…/<name>.onnx + .onnx.json)
# macOS: piper-tts 1.8's espeak keeps its data path in a ~160-char buffer; a longer
# path silently falls back to the wheel's build-machine path. Symlink it short:
ln -sfn "$(piperenv/bin/python -c 'import piper,os;print(os.path.dirname(piper.__file__))')/espeak-ng-data" ~/.cache/esd
ESPEAK_DATA_PATH=~/.cache/esd piperenv/bin/python bench/voices/compare_voices.py <voices_dir> <out_dir>
ESPEAK_DATA_PATH=~/.cache/esd piperenv/bin/python bench/voices/word_voices.py bench/voices/words.txt <voice.onnx>...
```

## Natural (human) Spanish speech sources — licence-checked

| source | what | licence | verdict |
|---|---|---|---|
| Tatoeba (spa audio) | sentences, few speakers | 37/40 sampled clips CC BY-NC-ND 3.0 (arh) or CC BY-NC 4.0 (marcelostockle); 3 with **no licence** | **unusable** (NC/ND; no licence = no reuse) |
| [Sharvard corpus](https://datashare.ed.ac.uk/handle/10283/574) (Edinburgh DataShare) | 700 phonetically balanced Spain-Spanish sentences × 2 speakers (m/f), studio quality; two ~125 MB zips | CC BY 3.0 | **best fit** for sentence fixtures — attribute the authors |
| [Lingua Libre](https://commons.wikimedia.org/wiki/Category:Lingua_Libre_pronunciation-spa) (Wikimedia Commons) | single words / place names, many speakers, one file per download, licence in the API | CC BY-SA 4.0 per file | good for **isolated-word** fixtures; attribute speaker, share-alike |
| [OpenSLR 61](https://www.openslr.org/61/) (es_AR) / [71–75](https://www.openslr.org/) (CL, CO, PE, PR, VE) | crowdsourced sentences by region | CC BY-SA 4.0 | good for **accent variety**; large tarballs |
| [OpenSLR 94](https://www.openslr.org/94/) (MLS Spanish) | LibriVox audiobook read speech | CC BY 4.0 | usable; very large, read-aloud style |
| Mozilla Common Voice (es) | huge, many accents | CC0 | needs an account + terms acceptance to download |

None of these is *learner* (L2) Spanish; a real learner-accent clip (the open H6 item
in `qa/fixtures/speech/README.md`) still needs a consenting human recording.
