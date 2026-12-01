# Data annotation

The source datasets every model synthesizes from, the raw Label Studio
exports those syntheses were rated on, and the one script that turns the
emotion-tag dictionary into each provider's tag map.

- For how these exports were collected, see [`../label-studio/README.md`](../label-studio/README.md).
- For how they're scored into rankings and charts, see [`../scoring/README.md`](../scoring/README.md).
- For the benchmark's results, see the [main README](../README.md#results).

| File | What it is |
|---|---|
| [`bangla_tts_benchmark_dataset.xlsx`](bangla_tts_benchmark_dataset.xlsx) | The 211-sentence dataset (v0.4) that every model synthesizes. |
| [`tts-emotion-tag.xlsx`](tts-emotion-tag.xlsx) | The emotive tag dictionary. |
| [`utils.py`](utils.py) | Builds a per-model emotion-tag mapping from `tts-emotion-tag.xlsx` and writes it to `../config/` (e.g. `config/elevenlabs.json`), where [`../runner/emotion.py`](../runner/emotion.py) loads it at synthesis time. |
| `annotated-task.json` | Label Studio export: the 7-way naturalness star-rating project (211 tasks). Gitignored. |
| `gemini-elevenlabs.json`, `sarvam-soniox.json` | Label Studio exports: the two A/B pairing projects (211 tasks each). Gitignored. |

## The dataset

All 211 sentences are original. Names, phone numbers, order IDs and URLs are
fictional.

Each row has:

| Column | Meaning |
|---|---|
| `text` | Exactly what is sent to the TTS model |
| `spoken_form` | How a native Bangladeshi speaker reads it aloud: numbers, symbols and abbreviations expanded, English words in Bangla script |
| `accepted_variants` | Other correct readings, separated by `\|` |
| `category`, `difficulty` | Category code below; difficulty 1 easy, 2 moderate, 3 hard |
| `text_emotive`, `target_emotion`, `emotive_tags` | The sentence with emotive tags inserted, its target emotion, and the tags used |

The 12 categories follow the dataset's `Category_Summary` sheet. Difficulty 1
is easy, 2 moderate and 3 hard. "With digits" and "With Latin" count sentences
containing digits or Latin (English) letters.

| Code | Category | What it covers | Items | Difficulty 1 | Difficulty 2 | Difficulty 3 | With digits | With Latin | Share |
|---|---|---|---|---|---|---|---|---|---|
| PLN | `plain` | Plain everyday sentences | 27 | 27 | 0 | 0 | 0 | 0 | 12.8% |
| LNG | `long_form` | Long passages | 6 | 0 | 4 | 2 | 2 | 0 | 2.8% |
| NUM | `numbers` | Numbers, phone numbers, IDs | 28 | 8 | 12 | 8 | 27 | 2 | 13.3% |
| DTM | `date_time` | Dates and times | 15 | 6 | 4 | 5 | 15 | 1 | 7.1% |
| CUR | `currency_units` | Currency and units | 13 | 2 | 9 | 2 | 13 | 3 | 6.2% |
| ABR | `abbreviations` | Abbreviations | 16 | 5 | 6 | 5 | 3 | 7 | 7.6% |
| G2P | `g2p_conjuncts` | Pronunciation of conjunct letters | 24 | 0 | 24 | 0 | 0 | 0 | 11.4% |
| CMX | `code_mixed` | Mixed Bangla and English | 20 | 1 | 12 | 7 | 1 | 19 | 9.5% |
| PRN | `proper_nouns` | Names of places, people and brands | 12 | 0 | 12 | 0 | 0 | 0 | 5.7% |
| PRS | `prosody` | Questions and intonation | 16 | 0 | 16 | 0 | 0 | 0 | 7.6% |
| DOM | `domain` | Messages from banking, telecom, healthcare, e-commerce, government, education and customer support | 21 | 10 | 8 | 3 | 16 | 1 | 10.0% |
| EDG | `edge_cases` | URLs, emails, emoji, symbols, hashtags and special Unicode | 13 | 1 | 5 | 7 | 0 | 3 | 6.2% |
| | **Total** | | **211** | **60** | **112** | **39** | **77** | **36** | **100%** |

## Emotive tags

Every sentence has a target emotion and one or more tags. The dataset uses
43 tags of four kinds:

| Kind | Tags | Examples |
|---|---|---|
| Emotion | 20 | `[happy]`, `[calm]`, `[warm]`, `[serious]`, `[excited]` |
| Non-verbal | 10 | `[laugh]`, `[sigh]`, `[gasp]`, `[clear_throat]` |
| Delivery | 10 | `[whisper]`, `[softly]`, `[slowly]`, `[higher_pitch]` |
| Pause | 3 | `[short_pause]`, `[pause]`, `[long_pause]` |

Each provider writes tags differently, so [`../config/emotion_map.json`](../config/emotion_map.json)
translates every tag into the provider's own syntax at request time, for
example `[clears throat]` for ElevenLabs and `<throat-clearing>` for Gemini.

| Model | Input |
|---|---|
| Gemini 3.8 Flash | Tagged text (211 of 211 sentences) |
| ElevenLabs v4 | Tagged text (210 of 211) |
| Soniox TTS RT v2 | Tagged text (210 of 211) |
| Cartesia Sonic 3.6 | Tagged text (187 of 211) |
| Azure Neural | Plain text. Azure supports expressive styles, but the tagged output did not sound better, so plain text was used |
| Sarvam, OpenAI | Plain text, as these models do not support the tags |

## Building the emotion-tag maps

```bash
cd data-annotation
python3 utils.py tts-emotion-tag.xlsx --model elevenlabs --out ../config/elevenlabs.json
```

Supported models: `elevenlabs`, `gemini`, `cartesia`, `soniox`.
