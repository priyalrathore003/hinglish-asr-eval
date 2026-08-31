"""
parse_spoken_numbers — composes English/Hindi spoken numerals in text into
digit strings, distinguishing "read as one number" (twelve thousand five
hundred -> 12500) from "read as a digit sequence" (nine two seven -> 927).

Idempotent: text that's already digits is left untouched, since only
recognised number *words* are matched.
"""
import re

ONES = {
    "zero": 0, "oh": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19,
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90,
}
HINDI = {
    "shunya": 0, "ek": 1, "do": 2, "teen": 3, "tin": 3, "char": 4,
    "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "che": 6, "saat": 7,
    "sat": 7, "aath": 8, "ath": 8, "nau": 9,
}
MULTIPLIERS = {"hundred": 100, "thousand": 1000, "lakh": 100000,
               "crore": 10000000}

WORD_VALUES = {**ONES, **HINDI, **MULTIPLIERS}

TOKEN_RE = re.compile(r"\S+")


def _value(word: str):
    return WORD_VALUES.get(word.lower())


def _compose(values):
    """Values already known to be number-words. Digit-string reading for
    runs of plain 0-9 digits (phone/account numbers); arithmetic
    composition otherwise (amounts, counts)."""
    if len(values) > 1 and all(v <= 9 for v in values):
        return "".join(str(v) for v in values)
    total = current = 0
    for v in values:
        if v >= 100:
            if current == 0:
                current = 1
            current *= v
            if v >= 1000:
                total += current
                current = 0
        else:
            current += v
    total += current
    return str(total)


def parse_spoken_numbers(text: str) -> str:
    tokens = list(TOKEN_RE.finditer(text))
    out_parts = []
    last_end = 0
    i = 0
    while i < len(tokens):
        m = tokens[i]
        val = _value(m.group())
        if val is None:
            i += 1
            continue
        # extend the run while consecutive tokens are also number-words
        j = i
        values = []
        while j < len(tokens):
            v = _value(tokens[j].group())
            if v is None:
                break
            values.append(v)
            j += 1
        # emit text before the run, then the composed number
        out_parts.append(text[last_end:m.start()])
        out_parts.append(_compose(values))
        last_end = tokens[j - 1].end()
        i = j
    out_parts.append(text[last_end:])
    return "".join(out_parts)
