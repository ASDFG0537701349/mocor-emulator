#!/usr/bin/env python3
"""PAC in, screenshots out.   shoot.py FIRMWARE.pac [--out DIR] [--mode light|dark|both] [--big] [--only jar,reader,...]
                              [--card DIR] [--keys "reader: OK SHOT DOWN OK SHOT"]
The PAC is only read. Exit code: 0 all good, 1 a screen failed or a check found a problem, 2 bad input."""
import argparse, json, os, re, shutil, subprocess, sys, tempfile, time, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try:
    import unicorn, PIL
except ImportError:
    alt = "/usr/bin/python3"
    if os.path.realpath(sys.executable) != os.path.realpath(alt) and os.path.exists(alt) and not os.environ.get("MOCOR_PY") and subprocess.run([alt, "-c", "import unicorn, PIL"], capture_output=True).returncode == 0:
        os.environ["MOCOR_PY"] = "1"; os.execv(alt, [alt] + sys.argv)
    sys.exit("חסרות ספריות פייתון: unicorn, Pillow. התקנה (רק באישור המשתמש): python3 -m pip install --user unicorn Pillow")
from firmware import Pac

APPS = ["music", "jar", "reader", "contacts", "order"]
NAMES = dict(music="נגן מוזיקה", jar="מריץ JAR", reader="קורא קבצים", contacts="בחירת איש קשר", order="סידור סמלים", system="תפריטי המערכת")


def sample_card(d):
    """a small made-up memory card, nothing private in it"""
    for p in ("D", "E/Music", "E/Books", "E/Games"): os.makedirs(os.path.join(d, p), exist_ok=True)
    for t in ("ניגון שמחה", "ניגון הכנה", "ארבע בבות"):
        open(os.path.join(d, "E/Music", t + ".mp3"), "wb").write((b"\xff\xfb\x90\x64" + b"\0" * 413) * 900)
    open(os.path.join(d, "E/Books/ספר לדוגמה.txt"), "w", encoding="utf-8").write("\n\n".join(
        "פרק %s\n\nזהו טקסט לדוגמה שנכתב לצילום המסך. השורות נשברות לפי רוחב המסך, והעמוד מתחלף במקשי החצים. אפשר גם לחפש מילה בתוך הספר ולהמשיך מהמקום שבו עצרת." % x for x in "אבגדהוזחט"))
    for n in ("Example Game", "Example Tool"):
        with zipfile.ZipFile(os.path.join(d, "E/Games", n.replace(" ", "") + ".jar"), "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("META-INF/MANIFEST.MF", "Manifest-Version: 1.0\r\nMIDlet-Name: %s\r\nMIDlet-Version: 1.0\r\nMIDlet-Vendor: Example\r\nMIDlet-1: %s,,Main\r\nMicroEdition-Configuration: CLDC-1.1\r\nMicroEdition-Profile: MIDP-2.0\r\n\r\n" % (n, n)); z.writestr("Main.class", b"\xca\xfe\xba\xbe")


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("pac"); ap.add_argument("--out"); ap.add_argument("--mode", choices=("light", "dark", "both"), default="both")
    ap.add_argument("--big", action="store_true"); ap.add_argument("--only", default=",".join(["system"] + APPS)); ap.add_argument("--card"); ap.add_argument("--keys")
    a = ap.parse_args(); t0 = time.time()
    if not os.path.isfile(a.pac): print("אין קובץ כזה:", a.pac); return 2
    try: pac = Pac(a.pac)
    except (KeyError, SystemExit) as e: print("אי אפשר לקרוא את הקובץ:", e); return 2
    out = os.path.abspath(a.out or os.path.join(os.path.expanduser("~/Downloads"), "צילומי מסך - " + os.path.splitext(os.path.basename(a.pac))[0]))
    if os.path.exists(out) and os.listdir(out) and not os.path.exists(os.path.join(out, "report.json")): print("התיקייה קיימת ולא נוצרה כאן, בחר --out אחר:", out); return 2
    keys = None
    if a.keys:
        app, _, k = a.keys.partition(":"); app = app.strip(); keys = k.split()
        if app not in APPS: print("ב---keys צריך אחת מ:", APPS); return 2
        a.only = app
    only = [x.strip() for x in a.only.split(",") if x.strip()]
    if set(only) - set(APPS + ["system"]): print("--only לא מוכר. אפשרי:", ["system"] + APPS); return 2
    modes = ["light", "dark"] if a.mode == "both" else [a.mode]; cand = pac.app_candidates()
    tmp = tempfile.mkdtemp(prefix="mocor-emu-"); card = os.path.join(tmp, "card"); os.makedirs(card)
    try:
        if a.card: 
            os.makedirs(card + "/D"); shutil.copytree(a.card, card + "/E")
        else: sample_card(card)
        jobs = []; missing = []
        for x in only:
            if x != "system" and not cand[x]: missing.append(x); continue
            for m in modes: jobs.append((x, m))
        run = []; res = {}; todo = [("crc", "")] + jobs; lim = max(2, min(5, (os.cpu_count() or 4) // 2))
        while todo or run:
            while todo and len(run) < lim:
                x, m = todo.pop(0); d = os.path.join(tmp, x + m); os.makedirs(d); c = os.path.join(d, "card")
                if x not in ("system", "crc"): shutil.copytree(card, c)
                spec = dict(pac=os.path.abspath(a.pac), app=x, mode=m, big=a.big, out=d, card=c, cand=cand.get(x, []), keys=keys)
                run.append((x, m, d, time.time(), subprocess.Popen([sys.executable, os.path.join(HERE, "worker.py"), json.dumps(spec)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)))
            for j in list(run):
                x, m, d, s, p = j
                if p.poll() is None and time.time() - s < 170: continue
                late = p.poll() is None
                if late: p.kill()
                txt = p.communicate()[0].decode("utf-8", "replace"); f = os.path.join(d, "result.json")
                r = json.load(open(f)) if os.path.exists(f) else dict(shots=[], error="לא הסתיים בזמן (המסך נתקע)" if late else (txt.strip().splitlines() or ["?"])[-1])
                r["dir"] = d; res[(x, m)] = r; run.remove(j)
            time.sleep(.05)
        from sheets import build
        if os.path.exists(out):                                    # our own earlier run: only our files are replaced
            for f in json.load(open(os.path.join(out, "report.json"))).get("files", []):
                q = os.path.join(out, f)
                if os.path.isfile(q) and os.path.abspath(q).startswith(out + os.sep): os.remove(q)
        os.makedirs(out, exist_ok=True)
        crc = res.pop(("crc", "")); bad = crc.get("veneers", []); files, problems, notes = build(res, jobs, NAMES, out, a.big)
        if not crc.get("crc_ok"): problems.insert(0, "חתימת ה-CRC של הקובץ שגויה: לא לצרוב")
        if bad: problems.insert(0, "%d קריאות שגויות בקוד המותאם (%s): הטלפון מאתחל את עצמו כשמגיעים אליהן. לא לצרוב" % (len(bad), ", ".join(bad[:4])))
        for x in missing: notes.append("%s: לא קיים בגרסה הזו (או לא במקום מוכר)" % NAMES[x])
        json.dump(dict(pac=os.path.abspath(a.pac), files=files + ["report.json"], problems=problems, notes=notes, seconds=round(time.time() - t0)), open(os.path.join(out, "report.json"), "w"), ensure_ascii=False, indent=1)
        print("תיקייה:", out); [print("גיליון:", os.path.join(out, f)) for f in files if "/" not in f]; print("מסכים בודדים:", sum("/" in f for f in files))
        print("בעיות:" if problems else "לא נמצאו בעיות"); [print(" -", p) for p in problems]
        if notes: print("הערות:"); [print(" -", n) for n in notes]
        print("זמן: %d שניות" % (time.time() - t0)); return 1 if problems else 0
    finally: shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__": sys.exit(main())
