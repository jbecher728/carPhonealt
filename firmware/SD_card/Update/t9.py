#VERSION: 4-CELL
#DATE: 2026-11-28
# T9 predictive text for the CarPhone keypad.
# The word list lives on the SD card (/sd/T9/en.t9) and is binary-searched
# straight from the file, so it costs almost no RAM. Words you spell
# yourself (ABC mode) are learned into /t9user.txt on the phone's flash.

KEYS = {"2": "abc", "3": "def", "4": "ghi", "5": "jkl", "6": "mno",
        "7": "pqrs", "8": "tuv", "9": "wxyz"}
LETTER_KEY = {}
for _k, _v in KEYS.items():
    for _c in _v:
        LETTER_KEY[_c] = _k
PUNCT = ".,?!'-@:;/()&1"
MODES = ("T9 Abc", "T9 abc", "T9 ABC", "Abc", "123")
MULTITAP_MS = 1000
MAX_LEN = 160
USER_MAX = 300


def word_digits(w):
    out = []
    for c in w.lower():
        k = LETTER_KEY.get(c)
        if k:
            out.append(k)
        elif c != "'":
            return None
    return "".join(out)


class T9Dict:
    def __init__(self, path="/sd/T9/en.t9", user_path="/t9user.txt"):
        self.path = path
        self.user_path = user_path
        self.user = {}
        self.available = False
        try:
            with open(path, "rb") as f:
                self.available = bool(f.read(1))
        except OSError:
            self.available = False
        try:
            with open(user_path) as f:
                for line in f:
                    w = line.strip()
                    d = word_digits(w)
                    if d:
                        self.user.setdefault(d, []).append(w)
        except OSError:
            pass

    @staticmethod
    def _line_at(f, pos):
        if pos <= 0:
            f.seek(0)
        else:
            f.seek(pos - 1)
            f.readline()
        start = f.tell()
        return start, f.readline()

    def _seek_first(self, f, key):
        """Return (pos, line) of the first line whose key >= key."""
        f.seek(0, 2)
        lo, hi = 0, f.tell()
        while lo < hi:
            mid = (lo + hi) // 2
            start, line = self._line_at(f, mid)
            if not line:
                hi = mid
                continue
            if line.split(b" ", 1)[0] < key:
                lo = start + len(line)
            else:
                hi = mid
        return self._line_at(f, lo)

    def lookup(self, seq):
        words = list(self.user.get(seq, ()))
        if self.available and seq:
            try:
                with open(self.path, "rb") as f:
                    _, line = self._seek_first(f, seq.encode())
                parts = line.split()
                if parts and parts[0] == seq.encode():
                    for w in parts[2:]:
                        w = w.decode()
                        if w not in words:
                            words.append(w)
            except OSError:
                pass
        if len(seq) == 1:
            for c in KEYS.get(seq, ""):
                if c not in words:
                    words.append(c)
        return words

    def stem(self, seq):
        """Best partial word for a key sequence that has no exact match."""
        best = None
        for d, ws in self.user.items():
            if d.startswith(seq):
                best = (0, ws[0])
                break
        if self.available and best is None:
            key = seq.encode()
            try:
                with open(self.path, "rb") as f:
                    _, line = self._seek_first(f, key)
                    for _ in range(40):
                        if not line or not line.startswith(key):
                            break
                        parts = line.split()
                        rank = int(parts[1])
                        if best is None or rank < best[0]:
                            best = (rank, parts[2].decode())
                        line = f.readline()
            except (OSError, ValueError, IndexError):
                pass
        if best is None:
            return None
        letters = best[1].replace("'", "")
        return letters[:len(seq)]

    def known(self, word):
        d = word_digits(word)
        if not d:
            return True
        return word.lower() in [w.lower() for w in self.lookup(d)]

    def learn(self, word):
        w = word.lower()
        d = word_digits(w)
        if not d or len(w) < 2 or len(w) > 16 or self.known(w):
            return False
        self.user.setdefault(d, []).insert(0, w)
        count = sum(len(v) for v in self.user.values())
        try:
            if count > USER_MAX:
                words = []
                for v in self.user.values():
                    words.extend(v)
                with open(self.user_path, "w") as f:
                    for x in words[-USER_MAX:]:
                        f.write(x + "\n")
            else:
                with open(self.user_path, "a") as f:
                    f.write(w + "\n")
        except OSError:
            pass
        return True


class T9Editor:
    """Keypad text entry: predictive T9, multi-tap ABC and digits."""

    def __init__(self, dictionary, text="", max_len=MAX_LEN):
        self.d = dictionary
        self.text = text
        self.max_len = max_len
        self.mode_i = 0 if dictionary.available else 3
        self.seq = ""
        self.cands = []
        self.ci = 0
        self.fallback = ""
        self.tap_key = None
        self.tap_i = 0
        self.tap_ms = 0
        self.zero_long_done = False
        self.spelled = [False] * len(text)

    # ---- text buffer (keeps a per-character "spelled in ABC mode" flag) ----
    def _push(self, s, spelled=False):
        if len(self.text) + len(s) > self.max_len:
            return False
        self.text += s
        self.spelled.extend([spelled] * len(s))
        return True

    def _pop(self, n=1):
        self.text = self.text[:-n]
        del self.spelled[len(self.text):]

    # ---- state ---------------------------------------------------------
    @property
    def mode(self):
        return MODES[self.mode_i]

    def word(self):
        """The word being composed (T9) with case applied, or ''."""
        if not self.seq:
            return ""
        if self.cands:
            w = self.cands[self.ci]
        else:
            w = self.fallback
        return self._case(w, self.text)

    def display(self):
        """(committed text, composing word)."""
        return self.text, self.word()

    def length(self):
        return len(self.text) + len(self.word())

    def _sentence_start(self, before):
        s = before.rstrip(" ")
        return not s or s[-1] in ".!?\n"

    def _case(self, w, before):
        m = self.mode
        if m.endswith("ABC"):
            return w.upper()
        if m.endswith("abc"):
            return w
        # "Abc": sentence case, plus the word "I"
        if w == "i" or w.startswith("i'"):
            w = "I" + w[1:]
        if self._sentence_start(before):
            return w[:1].upper() + w[1:]
        return w

    def _lookup(self, prev=""):
        self.cands = self.d.lookup(self.seq)
        self.ci = 0
        if not self.cands:
            stem = self.d.stem(self.seq)
            if stem:
                self.fallback = stem
            else:
                base = (prev or self.fallback).replace("'", "")
                base = base[:len(self.seq) - 1]
                while len(base) < len(self.seq) - 1:
                    base += KEYS[self.seq[len(base)]][0]
                self.fallback = base + KEYS[self.seq[-1]][0]

    def commit(self):
        w = self.word()
        if w:
            self._push(w)
        self.seq = ""
        self.cands = []
        self.fallback = ""
        self.tap_key = None

    def _room(self, n=1):
        return self.length() + n <= self.max_len

    def _add(self, s, spelled=False):
        return self._push(s, spelled)

    # ---- keys ------------------------------------------------------------------
    def key(self, k, now, longpress=False):
        """Feed one keypad key. Returns True if the text changed."""
        if longpress:
            return self._long(k)
        self.zero_long_done = False
        m = self.mode
        if k == "#":
            self.commit()
            self.mode_i = (self.mode_i + 1) % len(MODES)
            if not self.d.available and self.mode.startswith("T9"):
                self.mode_i = 3
            return True
        if k == "C":
            return self.backspace()
        if m == "123":
            if k in "0123456789*" and self._room():
                self._add(k)
                return True
            return False
        if k == "0":
            self.commit()
            self._add(" ")
            return True
        if k == "1":
            return self._multitap("1", PUNCT, now)
        if m.startswith("T9"):
            if k in KEYS:
                if not self._room():
                    return False
                self.tap_key = None
                prev = (self.cands[self.ci] if self.cands else self.fallback) if self.seq else ""
                self.seq += k
                self._lookup(prev)
                return True
            if k in ("*", "-"):
                return self.next_candidate(1)
            if k == "+":
                return self.next_candidate(-1)
            return False
        # Multi-tap ABC
        if k in KEYS:
            return self._multitap(k, KEYS[k] + k, now)
        return False

    def _long(self, k):
        if k == "C":
            return self.backspace()
        if k == "0" and not self.zero_long_done:
            self.zero_long_done = True
            if self.text.endswith(" "):
                self._pop()
                self._push("0")
                return True
        if k in KEYS and self.mode != "123" and not self.seq:
            # hold a key to type its digit
            if self.tap_key == k and self.text:
                self._pop()
            self.tap_key = None
            self._add(k)
            return True
        return False

    def _multitap(self, k, chars, now):
        if self.seq:
            self.commit()
        same = self.tap_key == k and (now - self.tap_ms) < MULTITAP_MS and self.text
        self.tap_ms = now
        if same:
            self.tap_i = (self.tap_i + 1) % len(chars)
            c = chars[self.tap_i]
            if k != "1":
                c = self._case(c, self.text[:-1])
            self._pop()
            self._push(c, k != "1")
            return True
        if not self._room():
            return False
        self.tap_key = k
        self.tap_i = 0
        c = chars[0]
        if k != "1":
            c = self._case(c, self.text)
        self._add(c, k != "1")
        return True

    def next_candidate(self, step):
        if not self.seq or len(self.cands) < 2:
            return False
        self.ci = (self.ci + step) % len(self.cands)
        return True

    def backspace(self):
        self.tap_key = None
        if self.seq:
            prev = self.cands[self.ci] if self.cands else self.fallback
            self.seq = self.seq[:-1]
            if self.seq:
                self._lookup(prev)
            else:
                self.cands = []
                self.fallback = ""
            return True
        if self.text:
            self._pop()
            return True
        return False

    def finish(self):
        """Commit everything and return the final message text."""
        self.commit()
        return self.text.strip()

    def learn_words(self):
        """Learn words the user spelled letter by letter (ABC mode)."""
        n = 0
        word = []
        flags = []
        for c, f in zip(self.text + " ", self.spelled + [False]):
            if c.isalpha() or c == "'":
                word.append(c)
                flags.append(f)
            else:
                if len(word) > 1 and all(flags) and self.d.learn("".join(word)):
                    n += 1
                word = []
                flags = []
        return n
