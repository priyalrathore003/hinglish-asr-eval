# Gnani Prisma v2.5 — Hinglish Code-Switching Evaluation

Priyal Rathore · 29 Aug 2026

## Summary

I ran 20 collections/banking-domain utterances through `stt/v3`, stratified across five conditions (English-matrix, Hindi-matrix, dense mid-sentence alternation, and Hindi/English monolingual controls), each on both clean 16kHz audio and an 8kHz mulaw telephony round-trip. Full methodology, harness, and raw data below and in the linked repo.

**Headline finding: language_code choice, not the acoustic model, is what determines whether this output is usable by downstream systems.**

- `hi-IN` transliterates English spans into Devanagari and applies ITN (e.g. "four thousand two hundred rupees" → `₹4,200`, written in Devanagari elsewhere in the sentence). For a customer needing to string-match transcripts against English keywords, IFSC codes, or reference numbers, this is opaque without an added transliteration step.
- `en-IN` returns fully Latin-script output for the same code-switched audio, directly comparable to how such text is usually stored downstream.
- **Recommendation: for code-switched Hindi-English input where the consuming system needs Latin-script text, request `en-IN`, not `hi-IN`.** This isn't documented as a recommendation anywhere I found — worth adding to the docs if it isn't already known internally.

## Results (en-IN, Latin-script, directly comparable to reference)

| Channel | WER | CER | Digit-entity accuracy |
|---|---|---|---|
| Clean (16kHz) | 4.5% | 1.1% | 100% |
| Telephony (8kHz mulaw round-trip) | 3.9% | 0.9% | 100% |

By stratum (clean channel):

| Stratum | WER | Digit acc |
|---|---|---|
| English-matrix (Hindi insertions) | 3.2% | 100% |
| Hindi-matrix (English insertions) | 5.3% | 100% |
| Dense mid-sentence alternation | 8.5% | 100% |
| Hindi control | 3.8% | 100% |
| English control | 0.0% | 100% |

**Every remaining error, across both channels, is a Latin-script spelling variant of a Hindi word — not a semantic error.** na/naa, par/per, hain/hai, se/say, waive/wave, jayegi/jaayegi, jayega/jaayega, dhanyavaad/dhanyavad. All digit entities — amounts, account numbers, phone-number-style digit strings — were recognised correctly at 100% across all 20 utterances and both channels. Dense code-switching costs roughly 5 points of WER over the controls, entirely in these spelling-variant substitutions, not deletions or insertions.

## Telephony channel

Degradation from the 8kHz mulaw round-trip was minimal — WER was actually marginally lower on telephony audio in this test, which is itself informative but should not be read as "telephony has no effect." **This test isolates codec quantization only** (bit-exact-verified mulaw encode/decode via a separately validated pipeline). It does not include real carrier-line noise, packet loss, cross-talk, or the acoustic conditions of an actual call center recording, all of which typically degrade ASR well beyond what codec quantization alone does. A fair claim from this data is "the mulaw codec transition itself is not a bottleneck here" — not "telephony conditions don't matter."

## Methodology

- 20 utterances, single speaker (me), self-recorded, one sitting, same device
- References written by the speaker; no second annotator
- Domain: collections/banking (EMIs, account numbers, settlement offers, payment reminders) — chosen to match Gnani's stated banking/insurance customer base
- Normalisation applied identically to reference and hypothesis before scoring: spoken numerals composed to digits (handles both English and Latin-script Hindi digit words, and multi-digit account-number style reads), currency symbol/word treated as content-neutral, punctuation stripped, digit-entity accuracy scored separately from WER via sequence alignment (not positional comparison, so one dropped digit doesn't cascade into every later digit reading as wrong)
- **hi-IN output is not included in the WER table above** — its Devanagari transliteration of English spans makes token-level WER against a Latin reference uninterpretable, not a meaningful comparison. Every claim above is en-IN only.

## Limitations

n=20 is small; strata have 4 utterances each. One speaker, one accent, one recording session — no speaker or dialect diversity. Self-recorded studio-quiet audio, not real call audio; the telephony condition is codec-only and doesn't cover network or environmental degradation a live call would have. References are self-written with no independent second annotator, so there's no inter-annotator check on the ground truth itself. These are what I'd fix first with more time and access to any real (anonymised) call data.

## Code

Harness, test set, and telephony conversion: **[[repo link](https://github.com/priyalrathore003/hinglish-asr-eval)]** (MIT, no Gnani data included — just the evaluation methodology and normalisation pipeline, reusable against any STT API)
