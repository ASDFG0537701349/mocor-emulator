"""System screens. The words, icons, wallpaper, colours and the SMS menu rows come out of the PAC;
the layout is a drawing of the phone's list / popup / icon-grid screens, not the phone's own window code."""
import os, struct
from PIL import Image, ImageDraw
from firmware import B, CUSTOM, Native
from draw import font, vis
rgb = lambda c: ((c >> 11) * 255 // 31, (c >> 5 & 63) * 255 // 63, (c & 31) * 255 // 31)
mix = lambda a, b, k: tuple(int(x + (y - x) * k) for x, y in zip(a, b))
lum = lambda c: .3 * c[0] + .59 * c[1] + .11 * c[2]
LISTS = [("הגדרות הטלפון", 0x1446D0)]                                # native menu groups drawn as full lists
POPUPS = [("דואר נכנס", 0x1455A8), ("רישומי שיחות", 0x698F10)]        # and as option popups
SMS = [("צ'אט: אפשרויות", [2, 0x20, 0x22, 0x17, 0xD, 0xF, 0x10, 0x11, 5, 8, 7, 0x12, 0x15, 4], 0x3A0002, False),
       ("הודעה חדשה: אפשרויות", [2, 0x27, 0x36, 0x28, 0x20, 0x22, 0x2A, 0x2C], 0x3A0006, False)]


class Look:
    def __init__(s, pac, nat, dark):
        s.bg, s.ink = rgb(nat.colour(0xFFFF)) if dark else (255, 255, 255), rgb(nat.colour(0, True)) if dark else (0, 0, 0)
        s.bar = None
        if dark:
            for i in range(8):
                k, c = struct.unpack_from("<II", pac.u, 0x88F62430 - B + 8 * i)
                if k == 0x4000010F: s.bar = rgb(c & 0xFFFF)
        im = None if s.bar else nat.decode(0x4000010F)
        s.bar = s.bar or (im.getpixel((im.width // 2, im.height // 2))[:3] if im else s.bg)
        im = nat.decode(0x40000183); s.sel = im.getpixel((0, im.height // 2))[:3] if im else (20, 110, 180)
        s.selink = (255, 255, 255) if lum(s.sel) < 170 else (0, 0, 0); s.line = mix(s.bg, s.ink, .18)
    def t(s, d, x, y, t, c=None, f=15, a="rm", w=None):
        F = font(f); v = vis(t)
        while w and F.getlength(v) > w and len(t) > 2: t = t[:-1]; v = vis(t + "…")
        d.text((x, y), v, fill=c or s.ink, font=F, anchor=a)
    def frame(s, title=None, base=None):
        im = base or Image.new("RGB", (240, 320), s.bg); d = ImageDraw.Draw(im); c = (240, 246, 252)
        d.rectangle((0, 0, 240, 17), fill=(0, 0, 0)); s.t(d, 6, 9, "12:45", c, 12, "lm"); d.rectangle((212, 5, 230, 13), outline=c); d.rectangle((214, 7, 225, 11), fill=c)
        for k in range(4): d.rectangle((190 + 4 * k, 11 - 2 * k, 192 + 4 * k, 13), fill=c)
        if title: d.rectangle((0, 18, 240, 46), fill=s.bar); d.line((0, 46, 240, 46), fill=s.line); s.t(d, 120, 32, title, f=16, a="mm", w=220)
        return im, d
    def keys(s, d, l="אישור", r="חזרה"):
        d.rectangle((0, 294, 240, 320), fill=s.bar); d.line((0, 294, 240, 294), fill=s.line); s.t(d, 8, 307, l, f=14, a="lm"); s.t(d, 232, 307, r, f=14)
    def rows(s, title, its):
        im, d = s.frame(title)
        for k, x in enumerate(its[:8]):
            y = 47 + 31 * k
            if k == 0: d.rectangle((0, y, 240, y + 30), fill=s.sel)
            else: d.line((10, y + 30, 230, y + 30), fill=s.line)
            s.t(d, 230, y + 15, x, s.selink if k == 0 else s.ink, w=214)
        if len(its) > 8: d.rectangle((1, 48, 3, 293), fill=s.line); d.rectangle((1, 48, 3, 48 + 245 * 8 // len(its)), fill=s.sel)
        s.keys(d); return im
    def popups(s, title, its):
        """as many pictures as needed to see every row"""
        out = []
        per = len(its) if len(its) <= 13 else 12
        for p in range(0, len(its), per):
            part = its[p:p + per]; h = min(24, 240 // len(part)); im, d = s.frame(title); y0 = 292 - h * len(part); d.rectangle((12, y0 - 2, 228, 293), fill=s.bar, outline=s.line)
            for k, x in enumerate(part):
                y = y0 + h * k
                if p + k == 0: d.rectangle((13, y, 227, y + h - 1), fill=s.sel)
                s.t(d, 220, y + h // 2, x, s.selink if p + k == 0 else s.ink, 14, w=200)
            s.keys(d); out.append(im)
        return out


def run(pac, mode, out):
    dark = mode == "dark"; nat = Native(pac, int(dark)); L = Look(pac, nat, dark); shots = []; err = []; note = []
    def add(cap, im, texts, rows=False):
        f = "%d.png" % (len(shots) + 1); im.convert("RGB").save(os.path.join(out, f))
        dup = sorted({x for x in texts if texts.count(x) > 1}) if rows else []
        shots.append(dict(file=f, caption=cap, texts=texts, cut=[], blank=False, dup=dup))
    def step(name, fn):
        nonlocal nat
        try: fn()
        except LookupError as e: note.append("לא צולם: %s (%s)" % (name, e)); nat = Native(pac, int(dark))
        except Exception as e: err.append("%s: %s" % (name, e)); nat = Native(pac, int(dark))
    def home():
        im = nat.decode(0x40000187)
        if not im: raise RuntimeError("אין רקע")
        im, d = L.frame(base=im.convert("RGB").resize((240, 320))); w = (240, 246, 252)
        L.t(d, 120, 80, "12:45", w, 46, "mm"); L.t(d, 8, 307, "תפריט", w, 14, "lm"); L.t(d, 232, 307, "אנשי קשר", w, 14); add("מסך הבית", im, [])
    def grid():
        its = pac.main_menu(); names = [pac.text(a) or CUSTOM.get(a) or "[%x]" % a for a, _, _ in its]; im, d = L.frame(names[0])
        foc = nat.decode(0x400000DA); n = (len(its) + 2) // 3; h = 247 // max(n, 3)
        for k, (_, pic, _) in enumerate(its):
            x, y = 200 - 80 * (k % 3), 47 + h * (k // 3) + h // 2; i = nat.decode(pic)
            if k == 0 and foc: im.paste(foc, (x - foc.width // 2, y - foc.height // 2), foc)
            if i: im.paste(i, (x - i.width // 2, y - i.height // 2), i)
            else: L.t(d, x, y, names[k], f=11, a="mm", w=76); err.append("אייקון לא מתפענח: " + names[k])
        L.keys(d); add("תפריט ראשי", im, names, True)
    step("מסך הבית", home); step("תפריט ראשי", grid)
    def group(cap, off, pop):
        g = pac.group(off)
        if not g: return
        for k, im in enumerate(L.popups(cap, g[1]) if pop else [L.rows(cap, g[1])]): add(cap + (" (המשך)" if k else ""), im, g[1], not k)
    for c, o in LISTS: step(c, lambda: group(c, o, False))
    for c, o in POPUPS: step(c, lambda: group(c, o, True))
    def sms(cap, codes, win, rcp):
        r = nat.sms_menu(codes, win, rcp)
        for k, im in enumerate(L.popups(cap.split(":")[0], r)): add(cap + (" (המשך)" if k else ""), im, r, not k)
    for q in SMS: step(q[0], lambda: sms(*q))
    return dict(shots=shots, error="; ".join(err) or None, note="; ".join(note) or None)
