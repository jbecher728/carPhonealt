import os as _os
HERE = _os.path.dirname(_os.path.abspath(__file__))
ROOT = _os.path.dirname(HERE)
FW = _os.path.join(ROOT, "build", "SD_card")   # run tools/build_firmware.py --dir build/SD_card first
import sys, os
sys.path.insert(0, _os.path.join(FW, "Update"))
from t9 import T9Dict, T9Editor
D = _os.path.join(FW, "T9", "en.t9")
U = "/tmp/t9user.txt"
if os.path.exists(U): os.remove(U)
d = T9Dict(D, U)
assert d.available
assert d.lookup("4663")[:2] == ["good", "home"], d.lookup("4663")
assert "don't" in d.lookup("3668")
assert d.lookup("2") [:3] == ["a", "b", "c"], d.lookup("2")
assert d.lookup("22222222") == []
print("stem 4355:", d.stem("4355"), "stem 7246:", d.stem("7246"))
# typing "hello world" with T9
e = T9Editor(d)
t = 0
def typ(keys, lp=False):
    global t
    for k in keys:
        t += 100; e.key(k, t, lp)
typ("43556"); assert e.word() == "Hello", e.word()
typ("0"); typ("96753"); assert e.word() == "world", e.word()
typ("1"); assert e.text == "Hello world.", e.text
typ("1"); assert e.text == "Hello world,", e.text
t += 2000
typ("0"); typ("4663"); assert e.word() == "good", e.word()
typ("*"); assert e.word() == "home"
typ("+"); assert e.word() == "good"
typ("C"); assert e.word() == "goo" or len(e.seq) == 3, (e.seq, e.word())
typ("3"); assert e.word() == "good"
typ("0"); assert e.text == "Hello world, good ", e.text
# sentence case after period
typ("1"); t += 2000
e.text = e.text.rstrip() ; e.text += ". "
typ("8447"); assert e.word() == "This", e.word()
typ("0")
# I capitalization
typ("4"); assert e.word() == "I", e.word()
typ("0")
# mode cycle: T9 Abc -> T9 abc -> T9 ABC -> Abc -> 123
typ("#"); assert e.mode == "T9 abc"
typ("#"); assert e.mode == "T9 ABC"
typ("43556"); assert e.word() == "HELLO"
typ("#"); assert e.mode == "Abc" and e.text.endswith("HELLO")
# multitap: 'k' = 5 5 ; then 'a' = 2 ; same key after timeout = new letter
typ("0")
typ("55"); assert e.text.endswith(" k"), repr(e.text[-3:])
t += 1500
typ("2"); assert e.text.endswith(" ka")
t += 1500
typ("2"); assert e.text.endswith(" kaa")
typ("22"); assert e.text.endswith(" kac"), e.text[-4:]   # cycles a->b->c
typ("#"); assert e.mode == "123"
typ("12"); assert e.text.endswith("12")
typ("C"); assert e.text.endswith("1")
typ("#"); assert e.mode == "T9 Abc"
# long-press 0 -> digit
e2 = T9Editor(d); t += 5000
e2.key("0", t); e2.key("0", t+400, True); e2.key("0", t+550, True)
assert e2.text == "0", repr(e2.text)
# max length
e3 = T9Editor(d, max_len=10)
for i in range(30):
    t += 2000; e3.key("2", t); e3.key("0", t+1)
assert e3.length() <= 10, e3.length()
# learning
e4 = T9Editor(d)
# T9 word "see" then spell "jay" in ABC mode, plus a junk T9 fallback word
for k in "733": t += 100; e4.key(k, t)
t += 100; e4.key("0", t)
for _ in range(3): e4.key("#", t)   # -> Abc
assert e4.mode == "Abc"
for k, n in (("9",4),("7",2),("2",3)):
    t += 1500
    for _ in range(n): t += 100; e4.key(k, t)
t += 1500; e4.key("#", t); e4.key("#", t); e4.key("#", t)  # wrap: 123 -> T9 Abc
assert e4.mode == "T9 abc" or e4.mode.startswith("T9"), e4.mode
e4.key("0", t)
for k in "99999": t += 100; e4.key(k, t)
e4.finish()
print("e4 text:", repr(e4.text))
assert e4.learn_words() == 1
assert d.lookup("972")[0] == "zqc", d.lookup("972")
assert "xxxww" not in [w.lower() for w in d.lookup("99999")]
d2 = T9Dict(D, U)
assert d2.lookup("972")[0] == "zqc"
# no dictionary -> starts in ABC mode
dn = T9Dict("/nonexistent", "/tmp/none")
en = T9Editor(dn); assert en.mode == "Abc"
en.key("#", 0); assert en.mode == "123"
en.key("#", 0); assert en.mode == "Abc", en.mode
# unknown sequence shows a fallback stem
e5 = T9Editor(d); e5.key("9", 0); e5.key("9", 1); e5.key("9", 2); e5.key("9", 3); e5.key("9", 4)
print("fallback for 99999:", e5.word())
assert e5.word() and len(e5.word()) == 5
print("ALL T9 TESTS PASSED")
