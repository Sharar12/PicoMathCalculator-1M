"""Number hiding (plan Step 2): numbers -> N1..N20, restore exactly.

Number words ("twelve thousand") are first turned into digits by rule.
Each hidden number is one model symbol; signs/operators stay in place.
"""
import re

MAX_NUMBERS = 20

_ONES = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
         "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
         "eighty": 80, "ninety": 90}
_SCALES = {"hundred": 100, "thousand": 1000, "million": 10**6, "billion": 10**9}
_WORD_NUM = re.compile(
    r"\b(?:a|an|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
    r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
    r"(?:[\s-](?:and\s+)?(?:hundred|thousand|million|billion|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
    r"one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen))*\b"
    r"(?:\s+point\s+(?:\d|zero|one|two|three|four|five|six|seven|eight|nine)\b(?:[\s-](?:\d|zero|one|two|three|four|five|six|seven|eight|nine)\b)*)?",
    re.I)


def words_to_number(text):
    """Convert one number-word phrase to a digit string, or None if not a number."""
    t = re.sub(r"\s+", " ", text.strip().lower().replace("-", " "))
    if " point " in t:
        int_part, frac_part = t.split(" point ", 1)
        frac_digits = []
        for w in frac_part.split():
            if w.isdigit():
                frac_digits.append(w)
            elif w in _ONES and _ONES[w] < 10:
                frac_digits.append(str(_ONES[w]))
            elif w == "and":
                continue
            else:
                return None
        base = words_to_number(int_part)
        return f"{base}.{''.join(frac_digits)}" if base else None
    tokens = [w for w in t.split() if w != "and"]
    if not tokens:
        return None
    if tokens[0] in ("a", "an"):
        if len(tokens) == 1:
            return "1"
        tokens = ["one"] + tokens[1:]
    total, current, seen = 0, 0, False
    for w in tokens:
        if w in _ONES:
            current += _ONES[w]; seen = True
        elif w in _TENS:
            current += _TENS[w]; seen = True
        elif w == "hundred":
            if current == 0: current = 1
            current *= 100; seen = True
        elif w in _SCALES:
            if current == 0: current = 1
            total += current * _SCALES[w]; current = 0; seen = True
        elif w.isdigit():
            current += int(w); seen = True
        else:
            return None
    return str(total + current) if seen else None


def numbers_to_digits(text):
    """Number words -> digits (fixed rule, plan §1). Digit numbers untouched."""
    def repl(m):
        if m.group(0).strip().lower() in ("a", "an"):  # article, not a number ("a triangle")
            return m.group(0)
        v = words_to_number(m.group(0))
        return v if v is not None else m.group(0)
    return _WORD_NUM.sub(repl, text)


_NUM_RE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+|\.\d+|\d+")


def hide(text):
    """Returns (hidden_text, numbers) where numbers[i] is the i-th hidden number's digits.
    Commas inside numbers are kept in the restored value normalised without commas."""
    text = numbers_to_digits(text)
    numbers = []

    def repl(m):
        if len(numbers) >= MAX_NUMBERS:
            raise ValueError(f"more than {MAX_NUMBERS} numbers")
        numbers.append(m.group(0).replace(",", ""))
        return f"N{len(numbers)}"
    hidden = _NUM_RE.sub(repl, text)
    return hidden, numbers


def restore(hidden, numbers):
    """Put numbers back: N1 -> numbers[0], ... (exact inverse of hide for digit input)."""
    def repl(m):
        idx = int(m.group(1))
        if idx < 1 or idx > len(numbers):
            raise ValueError(f"N{idx} has no matching number")
        return numbers[idx - 1]
    return re.sub(r"N(\d{1,2})(?!\d)", repl, hidden)  # N2x: token may glue to a letter (x^3-N2x)


def hide_command(command_hidden_slots, numbers):
    """Replace {s0}..{s19} slot markers in a generated command with N-tokens."""
    out = command_hidden_slots
    for i in range(len(numbers)):
        out = out.replace(f"{{s{i}}}", f"N{i + 1}")
    if "{s" in out:
        raise ValueError("command references a slot that is not in the request")
    return restore(out, numbers) if False else out
