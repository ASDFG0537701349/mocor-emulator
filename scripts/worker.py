"""One app in one display mode, in its own process (started by shoot.py)."""
import json, os, re, struct, sys, traceback
from PIL import Image, ImageDraw
from emu_core import Emu, Fault, FB
from firmware import Pac
from draw import font, vis
# OK = left softkey on this phone, CENTER = middle square key, GREEN = call key
KEY = dict(UP=1, DOWN=2, LEFT=3, RIGHT=4, GREEN=5, OK=0x16, CENTER=0x1B, BACK=0x17, RED=0x18, STAR=0x11, HASH=0x12, **{str(i): 7 + i for i in range(10)})
# (keys, caption); every row is one picture
PLAN = dict(
    music=[("", "פתיחה"), ("BACK", "תיקיות"), ("DOWN DOWN OK DOWN", "שירים"), ("OK", "מנגן"), ("GREEN", "הגדרות")],
    jar=[("", "רשימת אפליקציות"), ("DOWN", "בחירה"), ("OK", "אפשרויות")],
    reader=[("", "פתיחה"), ("OK", "בחירת זיכרון"), ("OK", "כרטיס זיכרון"), ("DOWN OK", "תיקיית ספרים"), ("DOWN OK", "דף בספר"), ("OK", "תפריט קריאה")],
    contacts=[("", "כל אנשי הקשר"), ("DOWN", "בחירה"), ("3", "חיפוש")],
    order=[("", "סידור"), ("DOWN DOWN", "בחירה"), ("OK", "הזזה")])
PEOPLE = [("אבא", "0500000001"), ("אמא", "0500000002"), ("דוגמה כהן", "0500000003"), ("דוגמה לוי", "0500000004"), ("המשרד", "030000005"), ("סבתא", "0500000006")]


class App(Emu):
    align_check = False
    def __init__(s, pac, spec):
        super().__init__(pac.u, spec["card"], log=lambda *a: 0, fast=True)
        s.timeout_us = 60 * 1000 * 1000; s.wid = None; s.cut = []; mode = 0 if spec["mode"] == "light" else 1; big = int(spec["big"])
        def nv():
            if s.r(0) == 0xC4FC: s.mu.mem_write(s.r(2), bytes((0x4E, mode, mode ^ 0x14, big))[:s.r(1)]); return 0
            return 1
        s.mk(0x880A1ABC, nv); s.mk(0x880A1AC4, 0)
        if spec["app"] == "music":                  # audio, timers and the media library are not emulated: "ok"
            for v in (0x882E2945, 0x882E1F11, 0x882E1E89, 0x882E1F4B, 0x882E1FF9, 0x882E2245, 0x882E1ED7, 0x885B6F6D, 0x885B6EC3, 0x8835B433, 0x885C9B4B): s.mk(v, 1)
        if spec["app"] == "contacts": s.phonebook()
    def mk(s, a, f): s.add_stub(a & ~1, lambda: s.ret(f() if callable(f) else f))
    def phonebook(s):
        fn = 0x88F99610
        def search(): s.w16(s.r(2), len(PEOPLE)); return 0x60200000
        def entry():
            st, b, ex, i = s.r(1), s.r(3), s.stk(0), s.stk(1)
            if i >= len(PEOPLE): return 0
            n, p = PEOPLE[i]; s.mu.mem_write(s.rd32(st), n.encode("utf-16le")); s.w16(st + 4, len(n)); s.w16(st + 6, 1)
            d = [int(c) for c in p] + [15] * (len(p) % 2)
            s.mu.mem_write(b, bytes([len(d) // 2 + 1, 0x81] + [d[k] | d[k + 1] << 4 for k in range(0, len(d), 2)]) + b"\xff\xff"); s.w32(ex, 0); return 1
        s.mk(0x88F99711, fn | 1); s.mk(fn, search); s.mk(0x8832AD9F, entry); s.mk(0x8832AD9B, 0); s.mk(0x88364C9B, 0)
    def img(s): return Image.frombytes("RGB", (240, 320), bytes(s.mu.mem_read(FB, 153600)), "raw", "BGR;16")
    @staticmethod
    def char_w(ch, f): return 0 if "\u0591" <= ch <= "\u05c7" else int(font(f * .92).getlength(ch) + .99)
    def s_draw(s):
        disp, clip, ms, st = s.r(1), s.r(2), s.r(3), s.stk(0); rect = lambda p: struct.unpack("<hhhh", s.mu.mem_read(p, 8))
        l, t, r, b = rect(disp); cl = rect(clip or disp); wp = s.rd32(ms); wl = struct.unpack("<H", s.mu.mem_read(ms + 4, 2))[0]
        tx = s.mu.mem_read(wp, wl * 2).decode("utf-16le", "replace").replace("\n", " ") if wp and wl else ""
        size = s.rd32(st); c = struct.unpack("<H", s.mu.mem_read(st + 4, 2))[0]; al = s.rd32(st + 8)
        s.texts.append(dict(text=tx, rect=(l, t, r, b))); s.ret(0)
        if not tx.strip(): return
        F = font(size * .92); W = r - l + 1; full = tx; w = F.getlength(vis(tx))
        while w > W and len(tx) > 1: tx = tx[:-1]; w = F.getlength(vis(tx))
        if len(tx) < len(full): s.cut.append(full)
        x = l if al in (0, 6) else r - w if al in (1, 7) else l + (W - w) / 2
        box = (max(0, cl[0]), max(0, cl[1]), min(240, cl[2] + 1), min(320, cl[3] + 1))
        if box[2] <= box[0] or box[3] <= box[1]: return
        m = Image.new("L", (240, 320), 0); ImageDraw.Draw(m).text((x, (t + b) / 2 + .5), vis(tx), fill=255, font=F, anchor="lm"); m = m.crop(box); bb = m.getbbox()
        if not bb: return
        box = (box[0] + bb[0], box[1] + bb[1], box[0] + bb[2], box[1] + bb[3]); m = m.crop(bb); part = s.img().crop(box)
        part.paste(((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31), (0, 0), m); px = part.tobytes(); n = part.width
        for y in range(part.height):
            q = px[3 * n * y:3 * n * (y + 1)]
            s.mu.mem_write(FB + 2 * (240 * (box[1] + y) + box[0]), b"".join(struct.pack("<H", (q[k] >> 3) << 11 | (q[k + 1] >> 2) << 5 | q[k + 2] >> 3) for k in range(0, 3 * n, 3)))
    def shot(s):
        s.texts = []; s.cut = []; s.wid = list(s.wins)[-1]; s.msg(0xF024); return s.img()


def run_app(pac, spec, out):
    app = spec["app"]; plan = PLAN[app]; err = None; a = None
    if spec["keys"]:
        plan = []; k = []
        for t in [x.upper() for x in spec["keys"]] + ["SHOT"]:
            if t == "SHOT":
                if k or not plan: plan.append((" ".join(k), " ".join(k) or "פתיחה")); k = []
            elif t in KEY or t.startswith("LONG_") and t[5:] in KEY: k.append(t)
            else: raise SystemExit("מקש לא מוכר: " + t)
    for va in spec["cand"]:                                         # the first candidate that really opens a window
        try:
            a = App(pac, spec); a.call(va, 0x60300000, 0x1234)
            if a.wins: err = None; break
            err = "לא נפתח חלון"
        except Exception as e: err = str(e)
        a = None
    if not a: return dict(shots=[], error=None, note="לא צולם, לא נפתח באמולטור (%s). לא אומר בהכרח שיש תקלה בטלפון" % err)
    shots = []; n = 0; note = None
    for keys, cap in plan:
        try:
            for k in keys.split():
                if not a.wins: break
                a.wid = list(a.wins)[-1]; a.key(KEY[k[5:] if k.startswith("LONG_") else k], long=k.startswith("LONG_"))
            if not a.wins: err = err or "האפליקציה נסגרה לפני המסך: " + cap; break
            im = a.shot()
        except Exception as e:
            m = re.search(r" pc=0x([0-9a-f]+)", str(e)); t = "נעצר במסך '%s' (%s): %s" % (cap, keys, e)
            if m and int(m[1], 16) < 0x88D00000: note = t + ". העצירה בתוך קוד המערכת, כנראה מגבלה של האמולטור"
            else: err = t
            break
        if shots and im.tobytes() == last: continue                # the key changed nothing: no second copy
        last = im.tobytes(); n += 1; f = "%d.png" % n; im.save(os.path.join(out, f))
        shots.append(dict(file=f, caption=cap, texts=[t["text"] for t in a.texts if t["text"].strip()], cut=a.cut, blank=len(im.getcolors(99999)) < 3))
    if not err:
        if not a.check_rom(): err = "האפליקציה כתבה על זיכרון הקושחה"
    return dict(shots=shots, error=err, note=note)


if __name__ == "__main__":
    spec = json.loads(sys.argv[1]); pac = Pac(spec["pac"])
    try:
        if spec["app"] == "crc": r = dict(crc_ok=pac.check_crc(), veneers=[hex(x) for x, _ in pac.bad_veneer_calls()])
        elif spec["app"] == "system": import system; r = system.run(pac, spec["mode"], spec["out"])
        else: r = run_app(pac, spec, spec["out"])
    except Exception as e: traceback.print_exc(); r = dict(shots=[], error="%s: %s" % (type(e).__name__, e))
    json.dump(r, open(os.path.join(spec["out"], "result.json"), "w"), ensure_ascii=False)
