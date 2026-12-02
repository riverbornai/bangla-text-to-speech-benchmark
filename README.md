# Bangla Text-to-Speech Benchmark

![Models: 7](https://img.shields.io/badge/models-7-2a78d6)
![Texts: 211](https://img.shields.io/badge/texts-211-1baf7a)
![Domains: 12](https://img.shields.io/badge/domains-12-4a3aa7)
![Modes: batch and streaming](https://img.shields.io/badge/modes-batch%20%7C%20streaming-eb6834)
![Most natural: ElevenLabs v4, 4.71 of 5](https://img.shields.io/badge/most%20natural-ElevenLabs%20v4%204.71%2F5-008300)
![A/B: ElevenLabs beat Gemini 68%](https://img.shields.io/badge/A%2FB-ElevenLabs%20over%20Gemini%2068%25-008300)
![A/B: Soniox beat Sarvam 91%](https://img.shields.io/badge/A%2FB-Soniox%20over%20Sarvam%2091%25-008300)
![Cheapest run: Soniox $0.14](https://img.shields.io/badge/cheapest%20run-Soniox%20%240.14-008300)
![Fastest first audio: Sarvam 37 ms](https://img.shields.io/badge/fastest%20first%20audio-Sarvam%2037%20ms-008300)
![Tested: October–November 2026](https://img.shields.io/badge/tested-Oct%E2%80%93Nov%202026-eda100)
[![License: MIT](https://img.shields.io/badge/license-MIT-e87ba4)](LICENSE)
[![Research by Riverborn Limited](https://img.shields.io/badge/research%20by-Riverborn%20Limited-0b0b0b)](https://riverborn.com)
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24728389.svg)](https://doi.org/10.5281/zenodo.24728389)

**A benchmark of 7 hosted Bangla text-to-speech (TTS) models on 211 sentences
across 12 domains, rated by people for naturalness, compared head to head
in A/B tests, and measured for intelligibility, cost, and batch and streaming
speed.**

Models tested: ElevenLabs v4, Gemini 3.8 Flash TTS, Soniox TTS RT v2, Sarvam
Bulbul v3, Cartesia Sonic 3.6, Azure Neural and OpenAI gpt-4o-mini-tts.
Tested in **October–November 2026**.

Results are also on Hugging Face: the [results dataset](https://huggingface.co/datasets/riverborn/bangla-tts-benchmark-results) and an interactive [leaderboard](https://huggingface.co/spaces/riverborn/bangla-tts-leaderboard).

> [!NOTE]
> **Research by [Riverborn Limited](https://riverborn.com)**, an AI solutions
> company from Dhaka, Bangladesh. We build agentic AI, generative AI and
> conversational AI (voice, chat and RAG). If you need help choosing a
> text-to-speech provider or building a voice product,
> **[book a call](https://riverborn.com/#book)** or email
> **[hello@riverborn.com](mailto:hello@riverborn.com)**.

> [!WARNING]
> Results reflect each provider's API as it behaved when we tested it.
> Vendors update models often, so check the [exact model IDs](#providers-and-exact-model-versions)
> and rerun the benchmark before relying on these numbers for a purchase decision.


## Table of contents

- [Results](#results)
  - [Naturalness](#naturalness)
  - [A/B test](#ab-test)
  - [Character error rate](#character-error-rate)
  - [Batch speed](#batch-speed)
  - [Streaming latency](#streaming-latency)
  - [Cost](#cost)
  - [Results by domain](#results-by-domain)
  - [Key findings](#key-findings)
- [Metrics](#metrics)
- [Methodology](#methodology)
  - [Test set](#test-set) and [scoring](#scoring)
  - [Test environment](#test-environment)
  - [Providers and exact model versions](#providers-and-exact-model-versions)
  - [Limitations](#limitations)
- [Reproduce it](#reproduce-it)
- [Add a provider](#add-a-provider)
- [Repository layout](#repository-layout)
- [Authors](#authors) · [About Riverborn](#about-riverborn)
- [License](#license) · [Citation](#citation)

---

## Results

> [!TIP]
> **In short:** listeners found ElevenLabs v4 the most natural Bangla voice
> (4.71 of 5), with Gemini 3.8 Flash a close second. Soniox came third and was
> the cheapest to run. In streaming, Sarvam, Cartesia and Soniox start speaking
> fastest (under 160 ms median), while ElevenLabs is slowest to start
> (658 ms). See [Key findings](#key-findings).

### Naturalness

Higher is better. Native Bangla listeners rated every clip from 1 star (very
unnatural or wrong) to 5 stars (sounds like a natural Bangla speaker), without
knowing which model made it. Brackets show the 95% confidence interval (CI),
calculated with the Wilson score method.

![Average star rating per model, with 95% confidence intervals](results/plots/naturalness.png)

| # | Provider | Model | Average rating [95% CI, Wilson] | 5 stars | 4 stars | 3 stars | 1 or 2 stars |
|---|---|---|---|---|---|---|---|
| 🥇 1 | ElevenLabs | `eleven_v4` | **4.71** [4.54–4.82] | 81.0% | 11.4% | 6.2% | 1.4% |
| 🥈 2 | Gemini | `gemini-3.8-flash-tts` | 4.51 [4.30–4.66] | 71.1% | 17.1% | 6.2% | 5.7% |
| 🥉 3 | Soniox | `tts-rt-v2` | 3.91 [3.66–4.14] | 37.0% | 40.3% | 10.0% | 12.8% |
| 4 | Sarvam | `bulbul:v3` | 3.51 [3.24–3.76] | 23.7% | 35.1% | 20.9% | 20.4% |
| 5 | Cartesia | `sonic-3.6` | 3.25 [2.98–3.51] | 17.5% | 26.5% | 34.6% | 21.3% |
| 6 | Azure | Neural | 2.77 [2.51–3.04] | 13.7% | 19.9% | 27.0% | 39.3% |
| 7 | OpenAI | `gpt-4o-mini-tts` | 2.72 [2.46–2.99] | 10.4% | 17.1% | 34.6% | 37.9% |

Each row sums to 100%, out of 211 ratings per model.

### A/B test

We ran two A/B tests, each between two models whose naturalness scores were
close, to find out which one listeners really prefer: ElevenLabs v4 against
Gemini 3.8 Flash (first and second, 4.71 vs 4.51), and Soniox against Sarvam
(third and fourth, 3.91 vs 3.51). Listeners heard the same sentence read by
both models and picked the better one. The table shows the share of
comparisons each model won against the other model in its pairing. Brackets show the 95% confidence interval (CI), calculated with the
Wilson score method. In both pairings the winner's lead is far outside the
range a coin flip would give.

![Share of A/B comparisons won in each pairing](results/plots/ab_test.png)

| Pairing | Winner | Winner's share [95% CI, Wilson] | Comparisons |
|---|---|---|---|
| ElevenLabs v4 vs Gemini 3.8 Flash | **ElevenLabs v4** | **68.2%** [61.7–74.2] | 144 of 211 |
| Soniox TTS RT v2 vs Sarvam Bulbul v3 | **Soniox TTS RT v2** | **91.0%** [86.4–94.2] | 192 of 211 |

### Character error rate

Lower is better. Every clip was transcribed by a speech-to-text model, Sarvam
Saaras v4, and the transcript was scored against the closest acceptable
reading of the sentence. "Perfect" is the share of clips transcribed with no
character errors. Transcription ([`speech-to-text.py`](scoring/speech-to-text.py))
ran from Mumbai; this scores Saaras' transcript against the expected text
and does not depend on where the audio itself was generated.

![Character error rate per model, from Sarvam Saaras v4 transcripts](results/plots/intelligibility.png)

| # | Provider | Model | CER | WER | Perfect clips |
|---|---|---|---|---|---|
| 🥇 1 | Gemini | `gemini-3.8-flash-tts` | **3.4%** | 8.0% | 71% |
| 🥈 2 | ElevenLabs | `eleven_v4` | 3.5% | **7.4%** | **73%** |
| 🥉 3 | Soniox | `tts-rt-v2` | 4.0% | 8.9% | 71% |
| 4 | Sarvam | `bulbul:v3` | 4.5% | 9.2% | 71% |
| 5 | Cartesia | `sonic-3.6` | 4.5% | 9.5% | 69% |
| 6 | OpenAI | `gpt-4o-mini-tts` | 5.4% | 11.6% | 59% |
| 7 | Azure | Neural | 5.9% | 11.4% | 63% |

The top five models are within about one percentage point of each other, so
treat those small gaps as close to a tie. This score measures how clearly one
speech recognizer understands each voice. It does not measure how natural the
voice sounds; see [Naturalness](#naturalness) for that.

### Batch speed

Measured in batch mode on all 211 sentences, synthesized by the
[runner](runner/README.md) running as a Google Cloud Run job, not a local
machine. Time is the full request, from sending the text to receiving the
complete audio. It includes network time.

![Mean request time per sentence for each model](results/plots/speed.png)

| Provider | Model | Mean time per sentence | Total for 211 sentences | Characters billed | RTF mean | RTF p50 | RTF p95 |
|---|---|---|---|---|---|---|---|
| Cartesia | `sonic-3.6` | **0.45 s** | 94 s | 14,686 | **0.135** | 0.124 | 0.213 |
| Azure | Neural | 0.52 s | 109 s | 9,458 | 0.145 | 0.147 | 0.215 |
| Sarvam | `bulbul:v3` | 0.88 s | 185 s | 9,458 | 0.275 | 0.272 | 0.339 |
| OpenAI | `gpt-4o-mini-tts` | 1.30 s | 274 s | 9,458 | 0.293 | 0.265 | 0.496 |
| ElevenLabs | `eleven_v4` | 1.43 s | 302 s | 11,542 | 0.353 | 0.348 | 0.445 |
| Gemini | `gemini-3.8-flash-tts` | 2.08 s | 439 s | 11,647 | 0.476 | 0.457 | 0.659 |
| Soniox | `tts-rt-v2` | 2.49 s | 520 s | 11,426 | 0.671 | 0.684 | 0.763 |

Models given emotive tags were sent more characters, because the tags count
as text. See [RTF](#real-time-factor-rtf) for how the real-time factor is
computed.

The fastest models are not the most natural ones: ElevenLabs is both the
most natural and mid-pack on speed, while Cartesia and Azure respond
fastest but rated lowest.

![Average star rating against mean time per sentence](results/plots/speed_vs_naturalness.png)

### Streaming latency

> [!IMPORTANT]
> **Network distance affects these numbers.** Every latency figure includes
> the network round trip to the provider's servers. Requests were answered
> from India (`asia-south1`), Europe (`europe-west8`) or the United States
> (`us-central1`, `us-west4`), as listed in the Region column. Treat these
> figures as what a client in that setup sees, not as each provider's
> best-case speed. Latency will be different from your location.

How quickly each streaming API starts and finishes speaking, measured on 100
sentences per model while the audio was streamed back in chunks (see
[Streaming setup](#streaming-setup)). Values are median (p50) / 95th
percentile (p95). Lower is better in every column.

![Streaming time to first audio byte per model: p50, p90 and p95](results/plots/ttfb_streaming.png)

| Provider | Model | Time to first audio | Time to complete audio | Mean session time | Real-time factor | Mean clip length | Location | Region |
|---|---|---|---|---|---|---|---|---|
| Sarvam | `bulbul:v3` | **37 ms** / **110 ms** | 0.61 s / 1.36 s | 0.82 s | 0.23 / 0.28 | 3.58 s | Mumbai, India | `asia-south1` |
| Cartesia | `sonic-3.6` | 123 ms / 220 ms | 0.41 s / 0.59 s | 0.48 s | 0.13 / 0.20 | 3.65 s | Iowa, USA | `us-central1` |
| Soniox | `tts-rt-v2` | 158 ms / 182 ms | 1.76 s / 3.74 s | 2.43 s | 0.68 / 0.75 | 3.40 s | Milan, Italy | `europe-west8` |
| Azure | Neural | 264 ms / 372 ms | **0.29 s** / **0.40 s** | **0.31 s** | **0.09** / **0.15** | 4.12 s | Las Vegas, USA | `us-west4` |
| Gemini | `gemini-3.8-flash-tts` | 483 ms / 616 ms | 1.39 s / 2.17 s | 1.61 s | 0.36 / 0.54 | 4.76 s | Iowa, USA | `us-central1` |
| OpenAI | `gpt-4o-mini-tts` | 564 ms / 1,108 ms | 1.06 s / 1.74 s | 1.26 s | 0.26 / 0.49 | 5.03 s | Las Vegas, USA | `us-west4` |
| ElevenLabs | `eleven_v4` | 658 ms / 817 ms | 1.29 s / 2.41 s | 1.62 s | 0.40 / 0.48 | 4.23 s | Iowa, USA | `us-central1` |

Every model has a real-time factor below 1, so audio arrives faster than it
plays and playback never has to pause. Soniox is the clearest example of why
both numbers matter: it starts speaking in 158 ms but takes the longest to
deliver the whole sentence (1.76 s). The p50 / p90 / p95 time-to-first-audio
values for every run are in [`results/data/streaming_latency.csv`](results/data/streaming_latency.csv).

![Streaming latency: time to first audio and time to complete audio (p50)](results/plots/latency_streaming.png)

### Cost

Each provider's published price, read from its own pricing page on
16 October 2026, applied to what our batch run actually used: the characters
sent, or the minutes of audio produced. Sorted from cheapest to most
expensive.

| Provider | Model | Published price | Audio produced | Cost of our run (211 sentences) | Source |
|---|---|---|---|---|---|
| Soniox | `tts-rt-v2` | $4 per 1M text tokens and $21.50 per 1M audio tokens, about $0.70 per hour of speech | 12.0 min | **$0.14** | [soniox.com/pricing](https://soniox.com/pricing) |
| Gemini | `gemini-3.8-flash-tts` | $0.50 per 1M text tokens and $9 per 1M audio tokens, about $0.0135 per minute | 17.5 min | $0.24 ($0.47 from 1 January 2027) | [ai.google.dev/gemini-api/docs/pricing](https://ai.google.dev/gemini-api/docs/pricing) |
| Sarvam | `bulbul:v3` | ₹3.00 per 1,000 characters pay as you go, ₹2.70 on Growth and Business | 12.6 min | ₹25.5 to ₹28.4, about $0.27 to $0.30 | [sarvam.ai/api-pricing](https://www.sarvam.ai/api-pricing) |
| Cartesia | `sonic-3.6` | $37.38 to $65 per 1M characters, by plan | 13.2 min | $0.55 to $0.95 | [cartesia.ai/pricing](https://cartesia.ai/pricing) |
| ElevenLabs | `eleven_v4` | $0.08 per 1,000 characters on every plan | 15.0 min | $0.92 | [elevenlabs.io/pricing/api](https://elevenlabs.io/pricing/api) |
| OpenAI | `gpt-4o-mini-tts` | $0.60 per 1M text tokens and $12 per 1M audio tokens | 17.7 min | Not confirmed | [developers.openai.com/api/docs/pricing](https://developers.openai.com/api/docs/pricing) |
| Azure | Neural | Not confirmed | 14.3 min | Not confirmed | [azure.microsoft.com/.../speech-services](https://azure.microsoft.com/en-us/pricing/details/cognitive-services/speech-services/) |

Notes:

- **Gemini's price doubles** on 1 January 2027, to $1 per 1M text tokens and
  $18 per 1M audio tokens.
- **Sarvam prices in rupees.** The dollar figure uses about ₹96 per US dollar.
- **Cartesia** bills credits, where 1 credit is 1 character. The range runs
  from the Scale plan's included rate to the Pro plan's overage rate.
- **OpenAI** bills audio in tokens but doesn't publish how many tokens a
  minute of audio uses, so its run cost can't be worked out from the page.
- **Azure's** pricing page loads its prices with JavaScript, and the amount
  couldn't be read. The page does list a free tier of 500,000 characters a
  month.
- Free credits, volume discounts and promotions are excluded.

![Average star rating against the cost of the 211-sentence run](results/plots/cost_vs_naturalness.png)

### Results by domain

Results for each of the 12 dataset domains, with the number of sentences
in brackets. The best model in each domain is in **bold**.

![Average star rating per model and domain](results/plots/naturalness_by_category.png)

**Naturalness** (average rating; higher is better)

| Domain | ElevenLabs | Gemini | Soniox | Sarvam | Cartesia | Azure | OpenAI |
|---|---|---|---|---|---|---|---|
| Plain (27) | **4.74** | 4.70 | 4.26 | 3.74 | 3.78 | 4.19 | 3.37 |
| Numbers (28) | **4.71** | 4.36 | 3.61 | 2.79 | 3.21 | 1.86 | 1.75 |
| Pronunciation (24) | **4.75** | 4.71 | 4.21 | 4.21 | 4.08 | 2.92 | 2.79 |
| Domain messages (21) | 4.33 | **4.52** | 3.76 | 3.29 | 2.33 | 2.52 | 2.48 |
| Code-mixed (20) | **4.65** | 4.20 | 4.55 | 3.80 | 3.85 | 2.70 | 3.50 |
| Abbreviations (16) | **4.56** | 4.38 | 3.56 | 2.94 | 2.62 | 1.75 | 2.56 |
| Prosody (16) | **5.00** | 4.69 | 4.12 | 3.75 | 3.25 | 3.00 | 3.19 |
| Dates and times (15) | **4.80** | 4.73 | 3.13 | 3.40 | 2.27 | 2.13 | 1.60 |
| Currency (13) | **4.62** | 4.00 | 4.00 | 2.69 | 2.77 | 2.69 | 2.31 |
| Edge cases (13) | **4.92** | 4.38 | 3.23 | 4.23 | 3.15 | 3.38 | 3.62 |
| Proper nouns (12) | **4.75** | 4.58 | 4.33 | 3.92 | 3.50 | 3.50 | 3.25 |
| Long-form (6) | **5.00** | **5.00** | 3.83 | 3.50 | 3.83 | 2.17 | 2.17 |

**A/B test** (winner's share, with the number of comparisons in brackets)

| Domain | ElevenLabs over Gemini | Soniox over Sarvam |
|---|---|---|
| Plain | 56% (27) | 89% (27) |
| Numbers | 71% (28) | 89% (28) |
| Pronunciation | 54% (24) | 96% (24) |
| Domain messages | 76% (21) | 100% (21) |
| Code-mixed | 60% (20) | 100% (20) |
| Abbreviations | 69% (16) | 69% (16) |
| Prosody | 88% (16) | 100% (16) |
| Dates and times | 67% (15) | 80% (15) |
| Currency | 69% (13) | 100% (13) |
| Edge cases | 62% (13) | 69% (13) |
| Proper nouns | 92% (12) | 100% (12) |
| Long-form | 83% (6) | 100% (6) |

![Character error rate per model and domain](results/plots/intelligibility_by_category.png)

**Character error rate** (lower is better)

| Domain | Gemini | ElevenLabs | Soniox | Sarvam | Cartesia | OpenAI | Azure |
|---|---|---|---|---|---|---|---|
| Plain | 0.5% | **0.2%** | **0.2%** | **0.2%** | 0.9% | 0.3% | **0.2%** |
| Numbers | 5.4% | 5.0% | 6.3% | 5.0% | **4.8%** | 15.6% | 13.9% |
| Pronunciation | **0.7%** | **0.7%** | 1.1% | 0.9% | 2.5% | 0.9% | 1.1% |
| Domain messages | 1.3% | **0.8%** | 1.6% | 5.1% | 2.2% | 5.3% | 2.4% |
| Code-mixed | 9.6% | 9.0% | **8.5%** | 8.7% | 10.2% | **8.5%** | 13.6% |
| Abbreviations | **4.0%** | 4.1% | 5.8% | 6.7% | 7.1% | 4.1% | 9.3% |
| Prosody | 1.8% | 1.8% | 1.5% | **1.2%** | 3.5% | **1.2%** | **1.2%** |
| Dates and times | **4.3%** | 6.9% | 9.9% | 11.3% | 14.1% | 6.7% | 13.5% |
| Currency | 14.6% | 15.2% | 17.7% | 15.5% | 18.2% | 16.1% | **13.6%** |
| Edge cases | 3.9% | 3.7% | 3.7% | 5.6% | **2.6%** | 6.4% | 9.2% |
| Proper nouns | 0.9% | 0.9% | **0.2%** | 0.9% | 0.7% | 2.6% | 0.7% |
| Long-form | **1.9%** | 2.1% | 2.5% | 2.3% | 2.0% | 2.6% | 2.5% |

Domains have 6 to 28 sentences each, so per-domain numbers are much
noisier than the overall scores. Treat naturalness gaps under about 0.3 and
small CER differences within a domain as ties. Currency, code-mixed
sentences and dates have the highest error rates for every model. Part of
this comes from writing conventions rather than speech: Saaras writes English
words in Bangla script, so an English reference never matches exactly.

### Key findings

- **ElevenLabs v4 sounds the most natural** (4.71 of 5). Listeners gave 81%
  of its clips the full 5 stars, and it beat Gemini in 68% of side-by-side
  comparisons. It costs about four times as much as Gemini, and is the
  slowest to start speaking in streaming (658 ms median).
- **Gemini 3.8 Flash and Soniox give the best balance of quality and
  price.** Both sound natural to most listeners and cost the least ($0.24
  and $0.14 for the full run). Soniox beat Sarvam in 91% of comparisons.
- **For voice agents, Sarvam, Cartesia and Soniox start speaking fastest.**
  Their median time to first audio is 37 ms, 123 ms and 158 ms, and all
  three stay at or under 220 ms at p95. OpenAI is the least predictable: its
  p95 (1,108 ms) is about twice its median.
- **The fastest models are not the most natural ones.** Cartesia and Azure
  return complete audio quickest, in batch and streaming, but listeners rated
  them among the least natural.
- **Numbers, dates and abbreviations separate the models.** For dates and
  times ElevenLabs averaged 4.80 while OpenAI averaged 1.60; on plain
  everyday sentences the gap between models is much smaller.
- **Gemini and ElevenLabs are the easiest to understand** (about 3.4% CER),
  and OpenAI and Azure the hardest (5.4% and 5.9%).

---

## Metrics

### Naturalness (average star rating)

Native Bangla listeners rated each clip 1 to 5 stars. We report the mean
rating per model, with a 95% Wilson score confidence interval (see
[Confidence intervals](#confidence-intervals) below).

### A/B win rate

The share of paired comparisons a model won when listeners heard it against
one other model on the same sentence and picked the better one:

```
win rate = wins / (wins + losses)
```

Win rates are only directly comparable between models that were actually
paired together.

### Character error rate (CER), the primary intelligibility metric

CER is the number of character edits needed to turn Sarvam Saaras v4's
transcript of a clip into the expected reading, divided by the number of
characters in that reading:

```
CER = (S + D + I) / N
```

where S, D and I are character substitutions, deletions and insertions
(Levenshtein distance), and N is the number of characters in the reference.
Both texts are normalized first: Unicode NFC, emotive tags removed,
punctuation removed, Bangla digits mapped to 0-9, lowercased, whitespace
collapsed, and spaces ignored (Bangla word spacing varies a lot). We report
**corpus-level** CER: edits and reference characters are summed over all
clips before dividing. Each clip is scored against whichever acceptable
reading (spoken form, an accepted variant, or the original text) is
closest.

### Word error rate (WER)

The same formula with words instead of characters. Bangla word boundaries
are inconsistent, so WER is reported alongside CER but CER is the primary
metric.

### Real-time factor (RTF)

`total_ms / 1000 / audio_seconds`: how many seconds of request time it took
to produce one second of audio. Below 1.0 means the request finished faster
than the clip plays back. It still includes the network distance between our
client and the provider, so it is not a network-free measure of the model's
own generation speed.

### Streaming latency metrics

Measured on every sentence while the audio is streamed back, timed from the
moment the request is sent:

- **Time to first audio (time to first byte, TTFB):** how long until the
  first piece of audio arrives. This is the silence before the voice starts
  speaking, so it matters most for voice agents. Under about 300 ms feels
  instant; above about 1 second feels slow.
- **Time to complete audio:** how long until the whole sentence has been
  generated and delivered. Matters when you need the full audio, for example
  to save it or send it as a voice message.
- **Mean session time:** the average time to complete audio across all
  sentences.
- **Real-time factor:** time to complete audio divided by how long the audio
  plays. Below 1 means audio arrives faster than it plays, so playback never
  has to pause.
- **p50 / p90 / p95:** the median is the typical sentence (half were faster,
  half slower); p90 and p95 are the slow cases, faster than 90% or 95% of
  sentences.

### Confidence intervals

A **confidence interval (CI)** is the range, shown in square brackets after a
number, that the true value very likely falls in. We tested 211 sentences, not
every possible Bangla sentence, so a different sample would give a slightly
different result; the CI shows how much. "95%" means that if the test were
repeated many times, the range would contain the true value 95 times out of
100. For example, ElevenLabs' **4.71 [4.54–4.82]** means we measured 4.71 and
are 95% sure the true average rating is between 4.54 and 4.82.

The **Wilson score** is the method used to calculate every CI in this README:

- **A/B win rate** (a proportion): the Wilson interval on wins ÷ comparisons
  ([`build_ab_leaderboard.py`](scoring/build_ab_leaderboard.py)).
- **Naturalness** (an average star rating): the Wilson formula needs a share
  between 0 and 1, so the 1–5 average is rescaled with
  `(rating − 1) / 4`, the Wilson interval is computed with n = 211 ratings,
  and both ends are converted back to stars with `1 + 4 × value`
  ([`make_plots.py`](scoring/make_plots.py)).

The Wilson interval is used instead of the simple p ± 1.96·√(p(1−p)/n)
formula because it stays inside the scale and stays accurate near the ends,
such as ElevenLabs' 4.71 out of 5.

All of them account for the test set being a sample of 211 sentences, not the
full space of possible Bangla text. Two models whose intervals overlap may
not really differ.

### Cost metrics

- **Published price:** each provider's own pay-as-you-go rate, read from
  its pricing page.
- **Cost of our run:** that price applied to what the 211-sentence run
  actually used (characters sent, or minutes of audio produced).

See [Cost](#cost) for the full table and sources.

## Methodology

### Test set

- **211 original Bangla sentences** across 12 domains, written to cover the
  text that trips up TTS models: plain (27), numbers (28), pronunciation
  (24), domain messages (21), code-mixed Bangla and English (20),
  abbreviations (16), prosody (16), dates and times (15), currency (13),
  edge cases (13), proper nouns (12) and long-form (6). They carry 43
  emotive tags such as `[warm]`, `[laugh]` or `[short_pause]`.
- **Fixed for every model.** Every model read the same sentences from
  [`data-annotation/bangla_tts_benchmark_dataset.xlsx`](data-annotation/bangla_tts_benchmark_dataset.xlsx).
  Its columns, domains and emotive tags are documented in
  [`data-annotation/README.md`](data-annotation/README.md).
- **Streaming latency** was measured on 100 sentences per model.

### Scoring

- **Blind human ratings.** Clips were rated in
  [Label Studio](https://labelstud.io) without the model name.
  - **Naturalness:** all 7 models per sentence, rated 1–5 stars by 9 native
    Bangla raters (211 ratings per model).
  - **A/B:** two pairings, 211 sentences each: Gemini vs ElevenLabs (3
    raters) and Soniox vs Sarvam (1 rater).
- **Intelligibility** needs no human raters: every clip was transcribed by
  Sarvam Saaras v4 and scored against the expected reading (see
  [CER](#character-error-rate-cer-the-primary-intelligibility-metric)).
- **Synthesis and scoring are separate.** The [runner](runner/README.md)
  only calls the TTS APIs and stores the audio untouched in its native
  format; scoring never calls a TTS API.

Every rating, with anonymised rater IDs, is in
[`results/data/`](results/data/), so the results can be recomputed. How the
ratings were collected: [`label-studio/README.md`](label-studio/README.md).
How they were scored: [`scoring/README.md`](scoring/README.md).

### Test environment

- **Client:** the [runner](runner/README.md), running as a Google Cloud Run
  job, not a local machine. Batch and streaming requests were sent from there.
- **Servers:** requests went to each provider's standard public endpoint,
  answered from the regions in [`config/provider_regions.json`](config/provider_regions.json):
  India (Sarvam), Europe (Soniox) or the United States (all others).
- **Effect:** naturalness, intelligibility and cost don't depend on where
  the client is. Latency does: every latency figure includes the network
  round trip to the provider's servers, so providers with servers farther
  away look slower than they would for a nearby client.

### Batch setup

Each sentence is sent to the provider in a single request, using the settings
in [`config/providers.yaml`](config/providers.yaml). Time is the wall-clock
request time, from sending the text to receiving the complete audio.

### Streaming setup

Each sentence is sent with the runner's `--stream` flag, and the provider
sends the spoken audio back in small chunks while it is still generating the
rest. Every sentence is timed from the moment the request is sent; the
arrival of the first audio byte and of the last chunk are recorded in each
run's `manifest.jsonl`. [`streaming_latency.py`](scoring/streaming_latency.py)
summarises the manifests into one CSV, and [`plot_ttfb.py`](scoring/plot_ttfb.py)
draws the time-to-first-audio chart from it.

### Providers and exact model versions

| Provider | Model | Voice | Language setting | Emotive tags | Location | Streaming region |
|---|---|---|---|---|---|---|
| ElevenLabs | `eleven_v4` | `george` | `bn` | yes | Iowa, USA | `us-central1` |
| Google Gemini | `gemini-3.8-flash-tts` | `Kore` | `bn-BD` | yes | Iowa, USA | `us-central1` |
| Soniox | `tts-rt-v2` | `Adrian` | `bn` | yes | Milan, Italy | `europe-west8` |
| Sarvam AI | `bulbul:v3` | `shubh` | `bn-IN` | no | Mumbai, India | `asia-south1` |
| Cartesia | `sonic-3.6` | voice ID `ef191366-f52f-447a-a398-ed8c0f2943a1` | `bn` | yes | Iowa, USA | `us-central1` |
| Azure | Neural | `bn-BD-NabanitaNeural` | `bn-BD` | no | Las Vegas, USA | `us-west4` |
| OpenAI | `gpt-4o-mini-tts` | `alloy` | none | no | Las Vegas, USA | `us-west4` |

Every model ID, voice and format is set in
[`config/providers.yaml`](config/providers.yaml), the only place they live.

### Limitations

- **One rater per sentence.** Each naturalness task was rated by one of 9
  raters, so a strict or lenient rater shifts every model in that sentence
  together. Rankings are fair across models, but absolute averages depend on
  who rated.
- **One voice per model.** Each model was tested with a single voice. A
  different voice from the same provider may score differently.
- **Different inputs.** Gemini, ElevenLabs, Soniox and Cartesia received
  emotive tags, while Sarvam, Azure and OpenAI got plain text. Sarvam and
  OpenAI don't support the tags. Azure does, but its tagged output did not
  sound better, so it was given plain text.
- **Accent.** Sarvam supports Indian Bengali (`bn-IN`) only, and OpenAI does
  not officially list Bengali. Some raters may have marked down an accent
  rather than an error.
- **Latency depends on the network.** Streaming latency was measured on 100
  sentences per model, from one client setup, against servers in India,
  Europe and the United States. We ran the client as close to each
  provider's servers as we could, but the remaining distance still adds to
  every latency figure and affects providers unequally (see
  [Test environment](#test-environment)).
- **Prices change.** Costs use list prices from 16 October 2026. OpenAI's and
  Azure's could not be confirmed from their pricing pages.

### Conflict of interest

The benchmark was designed, run and funded by Riverborn Limited, which paid
for all API usage. Riverborn Limited has no commercial relationship with any
of the providers tested: it is not a partner, reseller or investor of any of
them. No provider sponsored or reviewed this benchmark before publication.

---

## Reproduce it

### 1. Install

```bash
git clone https://github.com/riverbornai/bangla-text-to-speech-benchmark
cd bangla-text-to-speech-benchmark
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
```

You also need `ffmpeg` to measure the length of mp3 clips.

### 2. Add API keys

```bash
cp .env.sample .env      # fill in the keys for the providers you run
```

Gemini uses Google Application Default Credentials instead of a key
(`gcloud auth application-default login`).

### 3. Synthesize

```bash
# Smoke test: 5 sentences
python -m runner.main --provider elevenlabs --batch --limit 5 \
  --dataset data-annotation/bangla_tts_benchmark_dataset.xlsx --out local/audio

# Full run, batch then streaming
python -m runner.main --provider elevenlabs --batch --stream \
  --dataset data-annotation/bangla_tts_benchmark_dataset.xlsx --out local/audio
```

Each run writes the audio and a `manifest.jsonl` per model. Re-running with
the same `--run-id` skips finished sentences, so they are never billed
twice. See [`runner/README.md`](runner/README.md) for every flag.

### 4. Rate

Upload the `runs/` folder to a Cloud Storage bucket, build the blind rating
tasks and collect ratings in Label Studio, then export them as JSON:

```bash
cd label-studio
python3 make_tasks.py --bucket gs://your-bucket/tts-bench
```

[`label-studio/README.md`](label-studio/README.md) covers setup, the A/B
tasks and the export.

### 5. Score and draw the charts

```bash
cd scoring
python3 download_audio.py --bucket gs://your-bucket/tts-bench   # clips for transcription
python3 speech-to-text.py                                       # needs SARVAM_API_KEY
python3 build_stt_leaderboard.py                                # CER and WER
python3 rank_by_category.py                                     # naturalness
python3 rank_ab.py -i ../data-annotation/gemini-elevenlabs.json ../data-annotation/sarvam-soniox.json
python3 streaming_latency.py <dir-with-stream-manifests> --out-dir ../results/data
python3 make_plots.py && python3 plot_ttfb.py                   # -> results/plots/, results/data/
```

[`scoring/README.md`](scoring/README.md) explains each script and its inputs.

---

## Add a provider

See [`CONTRIBUTING.md`](CONTRIBUTING.md): a provider module in `runner/`, a
block in `config/providers.yaml`, its key in `.env.sample`, and a mocked test.

Pull requests with new providers, or fixes to provider settings, are
welcome. If you work at one of the providers tested and think your API was
configured unfairly, please open an issue and we will rerun it.

## Repository layout

```
config/providers.yaml          model IDs, voices, formats, prices (the only place they live)
config/provider_regions.json   region each provider answered from (streaming table)
config/emotion_map.json        tag translation per provider
config/*.json                  per-provider emotion-tag maps, built by data-annotation/utils.py
data-annotation/               the 211-sentence dataset, the emotive-tag dictionary and its map builder
runner/                        synthesis CLI (batch and streaming), dataset loader, providers
tests/runner/                  pytest for runner/; every provider call mocked
label-studio/                  Label Studio setup and the scripts that build blind rating tasks
scoring/                       ratings and transcripts -> rankings, CSVs and charts
results/data/                  published results (CSV)
results/plots/                 the README charts
docs/images/                   Label Studio screenshots
```

Result files:

| file | contents |
|---|---|
| [`results/data/streaming_latency.csv`](results/data/streaming_latency.csv) | streaming: time to first audio (p50 / p90 / p95), time to complete audio and RTF per model |
| [`results/data/naturalness.csv`](results/data/naturalness.csv) | naturalness: average star rating and 95% Wilson interval per model |
| [`results/data/ab_test.csv`](results/data/ab_test.csv) | A/B: wins per pairing, share won and 95% Wilson interval |
| [`results/data/intelligibility.csv`](results/data/intelligibility.csv) | intelligibility: CER, WER, strict CER and share of perfect clips per model |
| [`results/data/speed.csv`](results/data/speed.csv) | batch speed: mean request time per sentence |
| [`results/data/cost.csv`](results/data/cost.csv) | cost: billed characters, audio minutes and cost of the 211-sentence run |
| [`results/data/by_domain.csv`](results/data/by_domain.csv) | naturalness and CER per model and domain |
| [`results/data/ratings_naturalness.csv`](results/data/ratings_naturalness.csv), [`results/data/ratings_ab.csv`](results/data/ratings_ab.csv) | every star rating and A/B choice, with anonymised rater ids, to recompute the results |

## Authors

- **Md Nasim Uddin**, Riverborn Limited
- **Md Saiful Islam**, Riverborn Limited
- **Md Nasher Uddin**, Riverborn Limited
- **Md Akram Sheikh**, Riverborn Limited

## About Riverborn

This benchmark was designed and run by Md Nasim Uddin, Md Saiful Islam,
Md Nasher Uddin and Md Akram Sheikh at **[Riverborn Limited](https://riverborn.com)**,
an AI solutions company based in Dhaka, Bangladesh that builds AI systems for
clients worldwide. We build voice AI products, and we ran this benchmark to
find out which text-to-speech API actually works for Bangla.

What we build:

- 🤖 **Agentic AI:** autonomous AI agents and multi-agent systems that
  automate real business workflows
- ✨ **Generative AI:** AI products and MVPs built on large language
  models, taken from prototype to production
- 💬 **Conversational AI:** voice AI agents, chatbots, and RAG systems that
  answer from your own documents and data

Need help with AI? We'd like to hear from you.

- 🌐 Website: [riverborn.com](https://riverborn.com)
- 📅 Book a discovery call: [riverborn.com/#book](https://riverborn.com/#book)
- ✉️ Email: [hello@riverborn.com](mailto:hello@riverborn.com)
- 💼 [LinkedIn](https://www.linkedin.com/company/74964253) · [X](https://x.com/riverbornai) · [Facebook](https://facebook.com/riverbornai) · [GitHub](https://github.com/riverbornai)

## License

- **Code and the dataset:** [MIT](LICENSE). All 211 dataset sentences are
  original, and the names, phone numbers, order IDs and URLs in them are
  fictional.
- **Generated audio** is not included in this repository. It was produced by
  the providers' APIs, and reusing it is subject to each provider's terms.

## Citation

If you use this benchmark, please cite it using [`CITATION.cff`](CITATION.cff)
(GitHub's "Cite this repository" button).

DOI (all versions): [10.5281/zenodo.24728389](https://doi.org/10.5281/zenodo.24728389)

```bibtex
@software{riverborn2026banglatts,
  title     = {Bangla Text-to-Speech Benchmark: Hosted Bengali TTS APIs Rated for Naturalness, Intelligibility, Latency and Cost},
  author    = {Uddin, Md Nasim and Islam, Md Saiful and Uddin, Md Nasher and Sheikh, Md Akram},
  publisher = {Zenodo},
  year      = {2026},
  doi       = {10.5281/zenodo.24728389},
  url       = {https://doi.org/10.5281/zenodo.24728389},
  note      = {https://github.com/riverbornai/bangla-text-to-speech-benchmark}
}
```

## Acknowledgements

Thanks to the native Bangla listeners who rated every clip.
