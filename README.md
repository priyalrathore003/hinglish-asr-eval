# Hinglish ASR Evaluation Harness

Stratified evaluation methodology for code-switched (Hindi-English) speech-to-text,
built while evaluating Gnani Prisma v2.5. No vendor-specific data included — the
harness and test-set design are reusable against any STT API.

## What's here

- `spoken_numbers.py` — composes spoken numerals (English + Latin-script Hindi) into
  digit strings: "four thousand two hundred" -> "4200", "nine two seven" -> "927"
  (digit-string reading), handles the "eight hundred AND forty" connector case.
  14 tests in `test_spoken_numbers.py`.
- `evaluate.py` — WER/CER via Levenshtein alignment, digit-entity accuracy scored
  separately from word-level WER (and aligned rather than positional, so one
  dropped digit doesn't cascade), stratified reporting, per-utterance failure
  dump for manual categorisation.
- `to_telephony.py` — round-trips a WAV through 8kHz mulaw to simulate a telephony
  channel, using the stdlib `audioop` codec directly rather than a hand-rolled
  implementation (verified bit-exact by construction).
- `run_batch.py` — generic batch STT runner with a `--probe` mode to verify an
  API's response shape on one file before committing to a full batch run.

## Why this shape

Code-switched Hinglish breaks naive WER in ways worth designing around explicitly:
- Spoken numerals need composition, not per-word mapping, or "twelve thousand
  five hundred" scores as three separate wrong tokens instead of one right one.
- Digit entities (amounts, account numbers) matter more than word-level WER for
  many real use cases (e.g. collections calls) — a transcript can have low WER
  and still get the amount wrong, or vice versa. Score them separately.
- If the ASR output and your reference are in different scripts (e.g. Devanagari
  output vs Latin-script reference), WER is not interpretable at all. Check
  script consistency before trusting any WER number — `evaluate.py` reports it.

## Usage

```bash
python3 -m pytest test_spoken_numbers.py
python3 evaluate.py results.csv   # id,stratum,reference,hyp_clean,hyp_telephony
```

MIT licensed.
