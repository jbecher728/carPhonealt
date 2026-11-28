"""Build the CarPhone T9 dictionary (SD card: /T9/en.t9).

Format, one line per key sequence, sorted by key so the phone can binary
search it straight off the SD card without loading it into RAM:

    <digits> <rank> <word1> <word2> ...

Words on a line are ordered most-frequent first; <rank> is the frequency rank
of the first word (used to pick the best partial-word stem). Apostrophes are
kept in the word but skipped in the digits, so 3668 offers "don't".

Word frequencies: wordfreq (data CC BY-SA 4.0, https://github.com/rspeer/wordfreq).
"""
import re
import sys
from collections import defaultdict
from wordfreq import top_n_list

KEYS = {c: d for d, letters in {"2": "abc", "3": "def", "4": "ghi", "5": "jkl",
                                "6": "mno", "7": "pqrs", "8": "tuv", "9": "wxyz"}.items()
        for c in letters}
WORD = re.compile(r"^[a-z]+('[a-z]+)?$")
SINGLE_OK = {"a", "i", "u", "o"}


def digits(word):
    return "".join(KEYS[c] for c in word if c != "'")


def build(n_words, path):
    groups = defaultdict(list)
    rank_of = {}
    kept = 0
    for rank, w in enumerate(top_n_list("en", n_words * 3)):
        if kept >= n_words:
            break
        if not WORD.match(w) or len(w) > 16:
            continue
        if len(w) == 1 and w not in SINGLE_OK:
            continue
        key = digits(w)
        if w in rank_of:
            continue
        rank_of[w] = rank
        if len(groups[key]) < 10:
            groups[key].append(w)
        kept += 1
    lines = []
    for key in sorted(groups):
        words = groups[key]
        lines.append("%s %d %s\n" % (key, rank_of[words[0]], " ".join(words)))
    with open(path, "w", newline="\n") as f:
        f.writelines(lines)
    return kept, len(lines)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "en.t9"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 20000
    kept, keys = build(n, out)
    print("words:", kept, "keys:", keys)
