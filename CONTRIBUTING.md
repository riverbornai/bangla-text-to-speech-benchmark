# Contributing

Pull requests are welcome: new providers, fixes to provider settings, and
corrections to the docs. If you work at one of the providers tested and think
your API was configured unfairly, please open an issue and we will rerun it.

## Setup

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.sample .env   # add the keys for the providers you run
pytest -q             # every provider call is mocked; no API is billed
ruff check runner tests
```

## Add a provider

1. **Config.** Add a block to [`config/providers.yaml`](config/providers.yaml)
   with the model ID, voice, language code, output format, `max_chars` and
   price, plus links to the provider's docs. These values live only there.
2. **Module.** Add `runner/providers/<name>.py` with a `<Name>Batch` class, a
   `<Name>Stream` class and a `create(config)` function that picks one from
   `config.mode`. Follow [`runner/providers/base.py`](runner/providers/base.py):
   `synthesize(text)` returns a `SynthesisResult` (audio, format, sample rate,
   `total_ms`, `ttfb_ms` in stream mode only, billed characters, request ID).
   Register it in [`runner/providers/__init__.py`](runner/providers/__init__.py).
3. **Key.** Add its environment variable to [`.env.sample`](.env.sample).
4. **Test.** Add `tests/runner/providers/test_<name>.py` with a mocked response.
5. **Emotive tags (optional).** If the model supports them, add its column to
   `data-annotation/tts-emotion-tag.xlsx` and run `data-annotation/utils.py`.

Rules that keep the comparison fair:

- Send `item.text` unchanged: no SSML, text normalisation or pronunciation
  dictionaries in the baseline run.
- Use the provider's default speed, pitch and style. Record any non-default
  value in `providers.yaml`.
- Prefer lossless 24 kHz (or higher) output. If only MP3 exists, use the
  highest bitrate.
- If a sentence is longer than `max_chars`, mark it `unsupported`. Don't
  split it silently.
- Use the provider's official Python SDK where one exists, pinned in
  `runner/requirements.txt`.
- No retries: each sentence is one timed request, and a failure is recorded
  as an error.
- Never log API keys, request headers or full provider responses.

## Style

Python 3.12 with type hints. `ruff check runner tests` must pass.
