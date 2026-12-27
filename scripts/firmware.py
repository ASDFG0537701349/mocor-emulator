"""Reads a Mocor PAC: partitions, strings, menu groups, pictures, app entries. Read only."""
import struct
from unicorn import *
from unicorn.arm_const import *
from PIL import Image

B = 0x88000000
HE_COL = 18                                   # Hebrew column of the text tables


def crc16(buf):
    tab = []
    for i in range(256):
        c = i
        for _ in range(8): c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
        tab.append(c)
    c = 0
    for b in buf: c = (c >> 8) ^ tab[(c ^ b) & 255]
    return c


class Pac:
    def __init__(s, path):
        s.raw = d = open(path, "rb").read()
        if len(d) < 2124 or d[2116:2120] != struct.pack("<I", 0xFFFAFFFA): raise SystemExit("לא קובץ PAC תקין: " + path)
        n, off = struct.unpack_from("<II", d, 1076)[0], struct.unpack_from("<I", d, 1080)[0]
        s.parts = {}
        u16 = lambda a, k: d[a:a + 2 * k].decode("utf-16le", "ignore").split("\0")[0]
        for i in range(n):
            a = off + i * 2580
            name = u16(a + 4, 256); size, _, _, o = struct.unpack_from("<4I", d, a + 1540)
            if size and o: s.parts[name] = d[o:o + size]
        s.u, s.m = s.parts["UserImg"], s.parts["MMIRes"]
        s.mods = struct.unpack_from("<60I", s.m, 340)

    def check_crc(s): return struct.unpack_from("<HH", s.raw, 2120) == (crc16(s.raw[:2120]), crc16(s.raw[2124:]))

    # ---- words, branches ----
    def w(s, va): return struct.unpack_from("<I", s.u, va - B)[0]
    def inside(s, va): return B <= va < B + len(s.u)
    def bl(s, va):
        h, k = struct.unpack_from("<HH", s.u, va - B)
        if h & 0xF800 != 0xF000 or k & 0xD000 != 0xD000 and k & 0xD000 != 0x9000: return None
        sg = h >> 10 & 1; j1, j2 = k >> 13 & 1, k >> 11 & 1
        o = sg << 24 | (1 ^ j1 ^ sg) << 23 | (1 ^ j2 ^ sg) << 22 | (h & 0x3FF) << 12 | (k & 0x7FF) << 1
        t = va + 4 + (o - (1 << 25) if sg else o)
        return t if s.inside(t) else None
    def bls(s, va, n): return [t for t in (s.bl(va + i) for i in range(0, n, 2)) if t]

    # ---- texts ----
    def text(s, tid):
        mod, k = tid >> 16 & 0xFF, (tid & 0xFFFF) - 1
        if mod >= len(s.mods) or (mod and not s.mods[mod]): return None
        b = 320 + s.mods[mod] if mod else 1112
        try:
            h = struct.unpack_from("<11I", s.m, b)
            if h[0] != 0x60 or not 0 <= k < h[10]: return None
            t0 = struct.unpack_from("<I", s.m, b + h[9])[0]
            p = b + struct.unpack_from("<I", s.m, b + t0 + 4 * (HE_COL * h[10] + k))[0]
            f, n = struct.unpack_from("<HH", s.m, p)
            if n > 400: return None
            return s.m[p + 4:p + 4 + n].decode("utf-16le" if f & 0x80 else "latin1", "replace").rstrip("\0").strip() or None
        except struct.error: return None

    def group(s, off):
        """rows of a native menu group (28-byte record at UserImg+off): (title, [labels])"""
        p, ty, ti, _, _, _, n = struct.unpack_from("<7I", s.u, off)
        if not s.inside(p) or not 0 < n <= 30: return None
        ids = [struct.unpack_from("<I", s.u, p - B + 40 * k + 20)[0] for k in range(n)]
        return s.text(ti), [s.text(i) or CUSTOM.get(i) or "[%x]" % i for i in ids]

    def main_menu(s):
        """[(label id, picture id, handler)] from the table the menu code points at"""
        t = s.w(0x88B99FE0); n = s.u[0x88B99E7E - B]
        if not s.inside(t) or not 0 < n <= 12: t, n = 0x8842A2AC, 9
        r = [struct.unpack_from("<6I", s.u, t - B + 24 * i) for i in range(n)]
        return [(q[1], q[2], q[4]) for q in r if q[1] >> 28 == 4]

    # ---- pictures ----
    def picture(s, iid):
        """raw bytes of a picture id: override table first, then MMIRes module 0"""
        for i in range(32):
            k, _, _, p = struct.unpack_from("<4I", s.u, 0x88F7B300 - B + 16 * i)
            if not k: break
            if k == iid and s.inside(p): return s.u[p - B:p - B + 20000]
        if iid >> 16 != 0x4000: return None
        i = iid & 0xFFFF
        if not 0 < i < 591: return None
        O = struct.unpack_from("<591I", s.m, 1112 + 0x64 + 12 * 591); a = 1112 + O[i]
        return s.m[a:a + 160000]

    # ---- custom app entries, found from the places the system calls them ----
    def app_candidates(s):
        c = {"jar": [], "reader": [], "music": [], "order": [], "contacts": []}
        for lab, _, fn in s.main_menu():
            if lab == 0x4000F009 and fn & 1: c["jar"].append(fn & ~1)
            if lab == 0x4000F001 and fn & 1: c["reader"].append(fn & ~1)
        c["jar"] += s.bls(0x88D48E8E, 2); c["reader"] += s.bls(0x88EC010E, 2)
        for app, ptr, n in (("music", 0x88E6811C, 24), ("order", 0x8869CCEC, 64)):
            h = s.w(ptr)
            if h & 1 and s.inside(h) and h >= 0x88D00000: c[app] += s.bls(h & ~1, n)
        h = s.bl(0x88FB4BC4)
        if h: c["contacts"] += s.bls(h, 64)
        c["music"] = [x for x in c["music"] if x not in c["jar"]]
        return {k: list(dict.fromkeys(x for x in v if x >= 0x88D00000)) for k, v in c.items()}

    def bad_veneer_calls(s):
        """custom code that calls an ARM veneer with the Thumb bit set: the phone restarts on it"""
        bad = []
        for i in range(0xD00000, len(s.u) - 3, 4):
            w = struct.unpack_from("<I", s.u, i)[0]
            if w & 3 and s.inside(w) and w < B + 0xD00000 and s.u[(w & ~3) - B:(w & ~3) - B + 4] == b"\x04\xf0\x1f\xe5": bad.append((B + i, w))
        return bad


CUSTOM = {0x4000F001: "קורא קבצים", 0x4000F009: "מריץ JAR", 0x4000F002: "משחקים", 0x4000E902: "רשימה שחורה", 0x40000B51: "DV"}


class Native:
    """Runs single firmware functions (user image + kernel) for colours, menus and picture decoding."""
    HEAP, STK, FB, STOP = 0x60000000, 0x70000000, 0x64000000, 0x6F000000

    def __init__(s, pac, mode=1):
        m = s.m = Uc(UC_ARCH_ARM, UC_MODE_THUMB); s.pac = pac
        m.mem_map(B, 0x1000000); m.mem_write(B, pac.u)
        m.mem_map(0x80000000, 0x4000000)
        if "KernelImg" in pac.parts: m.mem_write(0x80A05E00, pac.parts["KernelImg"])
        m.mem_map(0x90000000, 0x1000000); m.mem_write(0x90000000, pac.m)
        m.mem_map(s.HEAP, 0x3000000); m.mem_map(s.FB, 0x200000); m.mem_map(s.STK, 0x100000); m.mem_map(s.STOP, 0x1000)
        s.hp = s.HEAP + 0x100; s.stubs = {}
        s.stub(0x810E35A8, s.alloc); s.stub(0x810E3706, lambda: 0)
        for a in (0x880A1CE4, 0x880A1D44): s.stub(a, lambda: 0)
        def nv():
            if s.r(0) == 0xC4FC: m.mem_write(s.r(2), bytes((0x4E, mode, mode ^ 0x14, 0))[:s.r(1)]); return 0
            return 7
        s.stub(0x880A1ABC, nv)
        s.stub(0x810E339C, lambda: s.alloc())
        s.stub(0x810E23E6, lambda: 0x1234)
        for a in (0x810E795E, 0x810E11D6, 0x810E250E, 0x810E25FC, 0x80CD0A38, 0x80DCC87C, 0x810E2A0A): s.stub(a, lambda: 0)
        s.stub(0x810E52B2, lambda: 1)
        s.base = s.hp

    def stub(s, a, f):
        a &= ~1; new = a not in s.stubs; s.stubs[a] = f
        if new: s.m.hook_add(UC_HOOK_CODE, s._h, begin=a, end=a)
    def _h(s, uc, a, sz, ud):
        v = s.stubs[a]()
        if v is not None: uc.reg_write(UC_ARM_REG_R0, v & 0xFFFFFFFF)
        uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
    def r(s, n): return s.m.reg_read(UC_ARM_REG_R0 + n)
    def w32(s, a, v): s.m.mem_write(a, struct.pack("<I", v & 0xFFFFFFFF))
    def r32(s, a): return struct.unpack("<I", s.m.mem_read(a, 4))[0]
    def alloc(s): n = s.r(0); a = s.hp; s.hp += (n + 31) & ~15; s.m.mem_write(a, b"\0" * n); return a
    def buf(s, b): a = s.hp; s.hp += (len(b) + 31) & ~15; s.m.mem_write(a, bytes(b)); return a
    def call(s, f, *a, arm=False):
        for i, x in enumerate(a): s.m.reg_write(UC_ARM_REG_R0 + i, x & 0xFFFFFFFF)
        s.m.reg_write(UC_ARM_REG_SP, s.STK + 0xF0000); s.m.reg_write(UC_ARM_REG_LR, s.STOP | 1)
        s.m.emu_start(f if arm else f | 1, s.STOP, timeout=20000000, count=80000000)
        if s.m.reg_read(UC_ARM_REG_PC) != s.STOP: raise RuntimeError("did not return")
        return s.r(0)

    def decode(s, iid):
        """a system picture through the phone's own decoder -> RGBA"""
        b = s.pac.picture(iid)
        if not b: return None
        if b[:4] == b"SGIF" or b[:3] == b"GIF":
            import io
            return Image.open(io.BytesIO(b[b.index(b"GIF8"):])).convert("RGBA")
        if b[:4] == b"sabm":
            w, h = struct.unpack(">HH", b[8:12])
            if b[12:15] != b"ABM": return Image.frombytes("RGBA", (w, h), b[12:12 + w * h * 4], "raw", "BGRA") if b[4:8] == b"\1\1\0\0" else None
            b = b[12:]
        s.hp = s.base; b = b[:60000]
        p = s.buf(b); info = s.buf(struct.pack("<II", p, len(b)) + b"\0" * 24); out = s.buf(b"\0" * 64)
        if s.call(0x880A1594, info, out, arm=True): return None
        w, h = struct.unpack("<HH", s.m.mem_read(out, 4))
        if not 0 < w <= 400 or not 0 < h <= 400: return None
        s.m.mem_write(s.FB, b"\0" * (4 * w * h))
        src = s.buf(struct.pack("<IIHHHHII", p, len(b), 0, 0, w - 1, h - 1, 0, 0) + b"\0" * 16)
        bufd = s.buf(struct.pack("<IIHHI", 2, 2, w, h, s.FB) + b"\0" * 32)
        dst = s.buf(struct.pack("<IHHHHI", bufd, 0, 0, w - 1, h - 1, 0) + b"\0" * 32)
        if s.call(0x880A17C4, src, dst, arm=True): return None
        return Image.frombytes("RGBA", (w, h), bytes(s.m.mem_read(s.FB, w * h * 4)), "raw", "BGRA")

    def colour(s, c, text=False):
        """colour after the phone's dark-mode mapping"""
        try: return s.call(0x88F62118 if text else 0x88F620D8, c) & 0xFFFF
        except Exception: return c

    def sms_menu(s, codes, win, recipient=False):
        """rows of the SMS options menu: the real menu code, with every layer that adds or removes rows"""
        s.hp = s.base; ctx = s.buf(b"\0" * 0x17000); s.m.mem_write(ctx + 0xD, b"\1"); s.m.mem_write(ctx + 0x13A22, bytes([0 if recipient else 1]))
        s.m.mem_write(ctx + 0x58E, b"\4\0"); s.m.mem_write(ctx + 0x13B2C, b"\4")
        s.stub(0x88364C9A, lambda: int(s.r(0) == win)); s.stub(0x88E37E90, lambda: 1); s.stub(0x88B483F6, lambda: 0)
        t = "שלום".encode("utf-16le"); p = s.buf(t)
        def sel(): s.w32(s.r(1), p); s.w32(s.r(2), len(t) // 2); return 1
        s.stub(0x88F9B198, sel)
        s.call(0x88F99972, ctx, s.buf(bytes(codes)), len(codes))
        n = s.m.mem_read(ctx + 0x11, 1)[0]; rows = list(s.m.mem_read(ctx + 0x1C, n))
        def gs():
            q = (s.pac.text(s.r(0)) or "?").encode("utf-16le"); s.w32(s.r(1), s.buf(q + b"\0\0")); s.w32(s.r(1) + 4, len(q) // 2); return 0
        s.stub(0x88B50CE8, gs); out = []
        lab = lambda c: s.call(0x88E36000, ctx, s.pac.u[0xFB4C64 + c]); q = lab(2)
        if bytes(s.m.mem_read(s.r32(q), 10)).decode("utf-16le", "replace") != "שליחה": raise LookupError("מבנה תפריט ההודעות בגרסה הזו שונה")
        for c in rows:
            q = s.call(0x88E36000, ctx, s.pac.u[0xFB4C64 + c]); a, k = s.r32(q), s.r32(q + 4) & 0xFF
            out.append(bytes(s.m.mem_read(a, 2 * k)).decode("utf-16le", "replace") if a else "[%02x]" % c)
        return out
