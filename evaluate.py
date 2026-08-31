#!/usr/bin/env python3
"""
Hinglish code-switched ASR evaluation harness.

Input : a CSV with columns
          id, stratum, reference, hyp_clean, hyp_telephony
        (leave hyp_* blank for utterances you haven't run yet)
Output: per-stratum WER/CER, digit-entity accuracy, and a per-utterance
        alignment dump so failures can be categorised by hand.

Stdlib only. No jiwer, no numpy.

NORMALISATION IS THE WHOLE BALLGAME for Hinglish. Every choice made here is
listed in normalisation_notes() and must be reproduced verbatim in the report.
An unstated normalisation pipeline makes a WER number meaningless.
"""

import csv
import re
import sys
import unicodedata
from collections import defaultdict

# --- normalisation ----------------------------------------------------------

from spoken_numbers import parse_spoken_numbers

# ... (NUM_WORDS below is now superseded by parse_spoken_numbers for
# composed amounts; kept only as a fallback for isolated words parse_spoken_
# numbers doesn't recognise as part of a larger run — see normalise().)
NUM_WORDS = {
    "zero": "0", "oh": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "ten": "10", "eleven": "11", "twelve": "12", "thirteen": "13",
    "fourteen": "14", "fifteen": "15", "sixteen": "16", "seventeen": "17",
    "eighteen": "18", "nineteen": "19", "twenty": "20", "thirty": "30",
    "forty": "40", "fifty": "50", "sixty": "60", "seventy": "70",
    "eighty": "80", "ninety": "90",
    # Hindi digits as commonly spoken in Latin script
    "shunya": "0", "ek": "1", "do": "2", "teen": "3", "tin": "3", "char": "4",
    "chaar": "4", "paanch": "5", "panch": "5", "chhe": "6", "che": "6",
    "saat": "7", "sat": "7", "aath": "8", "ath": "8", "nau": "9",
}

# Latin<->Devanagari is NOT handled. See normalisation_notes().

PUNCT = re.compile(r"[^\w\s\u0900-\u097F]", re.UNICODE)
WS = re.compile(r"\s+")
GROUPED_NUM = re.compile(r"(?<=\d),(?=\d)")
DEVA = re.compile(r"[\u0900-\u097F]")


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "")
    text = text.lower()
    text = GROUPED_NUM.sub("", text)      # 4,200 -> 4200 before punct strip
    text = text.replace("\u20b9", " rupees ")  # engine emits the symbol;
    text = text.replace("rs.", " rupees ")     # references say the word
    text = parse_spoken_numbers(text)     # composes "four thousand two
                                           # hundred" -> "4200" BEFORE
                                           # punctuation stripping, since it
                                           # needs word boundaries intact
    text = PUNCT.sub(" ", text)
    toks = WS.sub(" ", text).strip().split()
    return " ".join(toks)


def script_mix(text: str):
    """Fraction of alphabetic characters in Devanagari vs Latin.

    Gnani Prisma with input_language=Hindi returns English spans
    transliterated into Devanagari. That makes token-level WER against
    Latin-script references uninterpretable, so this ratio must be reported
    alongside every WER number in this document."""
    deva = len(DEVA.findall(text))
    latin = len(re.findall(r"[a-z]", text.lower()))
    tot = deva + latin
    return (deva / tot if tot else 0.0), tot


def normalisation_notes() -> str:
    return (
        "Normalisation applied identically to reference and hypothesis:\n"
        "  1. Unicode NFC, lowercased.\n"
        "  2. All punctuation stripped (Devanagari range preserved).\n"
        "  3. Spoken numerals composed to digits (parse_spoken_numbers): "
        "'four thousand two hundred' -> '4200', digit-string reads like "
        "'nine two seven' -> '927', English and Latin-script Hindi digit "
        "words (ek/do/teen/...) both handled, run before punctuation "
        "stripping so word boundaries survive.\n"
        "  4. Whitespace collapsed.\n"
        "  NOT handled: Latin-script Hindi vs Devanagari output are treated "
        "as different tokens. If the engine returns Devanagari for Hindi "
        "spans and the reference is Latin-script, WER is inflated and the "
        "number is not interpretable. Check script consistency before "
        "reading any WER in this report."
    )


# --- edit distance with alignment ------------------------------------------

def align(ref, hyp):
    """Levenshtein over sequences. Returns (S, D, I, ops)."""
    n, m = len(ref), len(hyp)
    d = [[0] * (m + 1) for _ in range(n + 1)]
    bp = [[None] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        d[i][0] = i
        bp[i][0] = "D"
    for j in range(1, m + 1):
        d[0][j] = j
        bp[0][j] = "I"
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if ref[i - 1] == hyp[j - 1]:
                d[i][j], bp[i][j] = d[i - 1][j - 1], "="
                continue
            sub, dele, ins = d[i - 1][j - 1] + 1, d[i - 1][j] + 1, d[i][j - 1] + 1
            best = min(sub, dele, ins)
            d[i][j] = best
            bp[i][j] = "S" if best == sub else ("D" if best == dele else "I")
    i, j, ops = n, m, []
    while i > 0 or j > 0:
        op = bp[i][j]
        if op == "=":
            ops.append(("=", ref[i - 1], hyp[j - 1])); i -= 1; j -= 1
        elif op == "S":
            ops.append(("S", ref[i - 1], hyp[j - 1])); i -= 1; j -= 1
        elif op == "D":
            ops.append(("D", ref[i - 1], "")); i -= 1
        else:
            ops.append(("I", "", hyp[j - 1])); j -= 1
    ops.reverse()
    S = sum(1 for o in ops if o[0] == "S")
    D = sum(1 for o in ops if o[0] == "D")
    I = sum(1 for o in ops if o[0] == "I")
    return S, D, I, ops


# --- entity accuracy --------------------------------------------------------

DIGIT_RUN = re.compile(r"\d+")


def digit_entities(norm_text: str):
    """Digit runs, in order. In collections a correct WER with a wrong
    account number or amount is still a failed call, so these are scored
    separately from WER."""
    return DIGIT_RUN.findall(norm_text)


def keyword_recall(ref_n, hyp_n, keywords):
    """Script-agnostic: did the domain-critical terms survive?

    Because English spans come back in Devanagari, exact string matching on
    English keywords under-counts. Supply each keyword as a list of accepted
    surface forms (Latin and Devanagari) in KEYWORDS below. This is the
    metric that maps to whether a collections call actually works."""
    found = tot = 0
    for forms in keywords:
        if any(f in ref_n for f in forms):
            tot += 1
            if any(f in hyp_n for f in forms):
                found += 1
    return found, tot


# Fill in the Devanagari surface forms you observe. Start from the first few
# transcripts rather than guessing — the engine's transliteration convention
# is an empirical fact, not something to predict.
KEYWORDS = [
    ["emi", "इ एम आई", "ईएमआई"],
    ["pending", "पेंडिंग"],
    ["payment", "पेमेंट"],
    ["settlement", "सेटलमेंट"],
    ["account", "अकाउंट", "खाता"],
    ["outstanding", "आउटस्टैंडिंग"],
    ["upi", "यूपीआई"],
    ["ifsc", "आईएफ़एससी"],
    ["rupees", "रुपये", "रुपए"],
]


# --- reporting --------------------------------------------------------------

def evaluate(rows, hyp_col):
    per_stratum = defaultdict(lambda: {"S": 0, "D": 0, "I": 0, "N": 0,
                                       "cS": 0, "cD": 0, "cI": 0, "cN": 0,
                                       "ent_ok": 0, "ent_tot": 0, "utts": 0})
    details = []
    for r in rows:
        hyp_raw = (r.get(hyp_col) or "").strip()
        if not hyp_raw:
            continue
        st = r["stratum"]
        ref_n, hyp_n = normalise(r["reference"]), normalise(hyp_raw)
        rt, ht = ref_n.split(), hyp_n.split()
        S, D, I, ops = align(rt, ht)
        cS, cD, cI, _ = align(list(ref_n.replace(" ", "")),
                              list(hyp_n.replace(" ", "")))
        b = per_stratum[st]
        b["S"] += S; b["D"] += D; b["I"] += I; b["N"] += len(rt)
        b["cS"] += cS; b["cD"] += cD; b["cI"] += cI
        b["cN"] += len(ref_n.replace(" ", ""))
        b["utts"] += 1
        re_, he_ = digit_entities(ref_n), digit_entities(hyp_n)
        # Aligned, not zipped: a single dropped digit run must not cascade
        # into every later position counting as wrong.
        eS, eD, eI, _ = align(re_, he_)
        b["ent_tot"] += len(re_)
        b["ent_ok"] += max(0, len(re_) - (eS + eD + eI))
        details.append((r["id"], st, S, D, I, len(rt), ops, re_, he_))
    return per_stratum, details


def pct(num, den):
    return f"{100.0 * num / den:.1f}%" if den else "n/a"


def report(rows, hyp_col, label):
    per_stratum, details = evaluate(rows, hyp_col)
    if not per_stratum:
        return f"\n## {label}\n\n(no hypotheses supplied)\n"
    out = [f"\n## {label}\n",
           "| Stratum | Utts | WER | CER | Sub | Del | Ins | Digit-entity acc |",
           "|---|---|---|---|---|---|---|---|"]
    tot = {k: 0 for k in ("S", "D", "I", "N", "cS", "cD", "cI", "cN",
                          "ent_ok", "ent_tot", "utts")}
    for st in sorted(per_stratum):
        b = per_stratum[st]
        for k in tot:
            tot[k] += b[k]
        out.append(
            f"| {st} | {b['utts']} | {pct(b['S']+b['D']+b['I'], b['N'])} "
            f"| {pct(b['cS']+b['cD']+b['cI'], b['cN'])} "
            f"| {b['S']} | {b['D']} | {b['I']} "
            f"| {pct(b['ent_ok'], b['ent_tot'])} |")
    out.append(
        f"| **all** | {tot['utts']} | {pct(tot['S']+tot['D']+tot['I'], tot['N'])} "
        f"| {pct(tot['cS']+tot['cD']+tot['cI'], tot['cN'])} "
        f"| {tot['S']} | {tot['D']} | {tot['I']} "
        f"| {pct(tot['ent_ok'], tot['ent_tot'])} |")
    out.append("\n### Per-utterance errors (for failure categorisation)\n")
    for uid, st, S, D, I, n, ops, re_, he_ in details:
        if S + D + I == 0:
            continue
        errs = [f"{o}:{a or '-'}->{b or '-'}" for o, a, b in ops if o != "="]
        out.append(f"- `{uid}` ({st}) S{S} D{D} I{I} / {n} tokens — "
                   + ", ".join(errs))
        if re_ != he_:
            out.append(f"    - digits: ref {re_} vs hyp {he_}")
    return "\n".join(out)


def main(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print("# Gnani ASR — Hinglish code-switching evaluation\n")
    print(f"Test set: {len(rows)} utterances, "
          f"{len(set(r['stratum'] for r in rows))} strata\n")
    print("```\n" + normalisation_notes() + "\n```")
    print(report(rows, "hyp_clean", "Clean channel (16 kHz PCM)"))
    print(report(rows, "hyp_telephony", "Telephony channel (8 kHz mulaw)"))
    print("\n## Limitations\n")
    print("Fill this in before sending. At minimum: n per stratum, single "
          "speaker, self-recorded rather than real call audio, references "
          "written by the speaker (no second annotator), and script-consistency "
          "status. State these before anyone asks.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "test_set.csv")
