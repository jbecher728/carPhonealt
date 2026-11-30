#VERSION: 4-CELL
#DATE: 2026-11-28
# Text message storage on the phone's flash.
#   /msgs/index.json   newest-first list of conversations
#   /msgs/<key>.txt    one line per message: "i|yymmddhhmm|text" (i=in, o=out)
import ujson as json
import os

DIR = "/msgs"
INDEX = DIR + "/index.json"
MAX_THREADS = 30
KEEP_MSGS = 60


def thread_key(number):
    """Same person whether the number arrives as +1 555... or 555..."""
    d = "".join(c for c in number if c.isdigit())
    return d[-10:] if len(d) >= 10 else (d or "unknown")


def _esc(text):
    return text.replace("\\", "\\\\").replace("\n", "\\n")


def _unesc(text):
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        if c == "\\" and i + 1 < len(text):
            n = text[i + 1]
            out.append("\n" if n == "n" else n)
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def _dec(b):
    try:
        return b.decode()
    except Exception:
        return "".join(chr(c) if c < 128 else "?" for c in b)


def find_name(phonebook_file, number):
    """Look a number up in the downloaded phonebook. Returns name or None."""
    key = thread_key(number)
    if key == "unknown":
        return None
    try:
        with open(phonebook_file, "rb") as f:
            for line in f:
                if b"\t" not in line:
                    continue
                name, num = line.rstrip(b"\r\n").split(b"\t", 1)
                if thread_key(_dec(num)) == key:
                    return _dec(name)
    except OSError:
        pass
    return None


class SmsStore:
    def __init__(self, base=DIR):
        self.base = base
        self.index_path = base + "/index.json"
        try:
            os.mkdir(base)
        except OSError:
            pass
        self.threads = self._load()

    def _load(self):
        try:
            with open(self.index_path) as f:
                data = json.load(f)
            return data if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def _save(self):
        try:
            with open(self.index_path, "w") as f:
                json.dump(self.threads, f)
        except OSError as e:
            print("sms index save:", e)

    def _path(self, key):
        return self.base + "/" + key + ".txt"

    def _find(self, key):
        for i, t in enumerate(self.threads):
            if t["k"] == key:
                return i
        return -1

    # ---- writing ---------------------------------------------------------
    def add(self, number, text, incoming, ts, name=None):
        key = thread_key(number)
        try:
            with open(self._path(key), "a") as f:
                f.write("%s|%s|%s\n" % ("i" if incoming else "o", ts, _esc(text)))
        except OSError as e:
            print("sms save:", e)
            return key
        i = self._find(key)
        if i >= 0:
            t = self.threads.pop(i)
        else:
            t = {"k": key, "n": number, "name": name, "u": 0, "c": 0}
        if name:
            t["name"] = name
        if incoming:
            t["n"] = number
            t["u"] = t.get("u", 0) + 1
        t["ts"] = ts
        t["p"] = text[:40].replace("\n", " ")
        t["c"] = t.get("c", 0) + 1
        self.threads.insert(0, t)
        while len(self.threads) > MAX_THREADS:
            old = self.threads.pop()
            self._remove_file(old["k"])
        self._save()
        if t["c"] > KEEP_MSGS + 20:
            self._trim(key)
            t["c"] = KEEP_MSGS
            self._save()
        return key

    def _trim(self, key):
        msgs = self._read_raw(key)
        try:
            with open(self._path(key), "w") as f:
                for line in msgs[-KEEP_MSGS:]:
                    f.write(line)
        except OSError:
            pass

    def _remove_file(self, key):
        try:
            os.remove(self._path(key))
        except OSError:
            pass

    def mark_read(self, key):
        i = self._find(key)
        if i >= 0 and self.threads[i].get("u"):
            self.threads[i]["u"] = 0
            self._save()

    def delete(self, key):
        i = self._find(key)
        if i >= 0:
            self.threads.pop(i)
            self._save()
        self._remove_file(key)

    # ---- reading -----------------------------------------------------------
    def _read_raw(self, key):
        try:
            with open(self._path(key)) as f:
                return f.readlines()
        except OSError:
            return []

    def messages(self, key, limit=25):
        """Last messages of a conversation, oldest first: [(incoming, ts, text)]"""
        out = []
        for line in self._read_raw(key)[-limit:]:
            parts = line.rstrip("\n").split("|", 2)
            if len(parts) == 3:
                out.append((parts[0] == "i", parts[1], _unesc(parts[2])))
        return out

    def thread(self, key):
        i = self._find(key)
        return self.threads[i] if i >= 0 else None

    def unread(self):
        return sum(t.get("u", 0) for t in self.threads)

    def label(self, t):
        return t.get("name") or t.get("n") or t["k"]
