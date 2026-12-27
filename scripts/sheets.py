"""Contact sheets, single pictures and the list of findings."""
import os, shutil
from PIL import Image, ImageDraw
from draw import font, vis
SUB = {"apps": "הקוד האמיתי מהקובץ, רץ באמולטור במחשב. הפונט של המחשב, לא של הטלפון",
       "system": "הדמיה: טקסטים, אייקונים, צבעים ושורות התפריט מתוך הקובץ. הסידור על המסך מצויר, לא צילום"}
MODE = dict(light="מצב בהיר", dark="מצב כהה")


def sheet(path, title, sub, cells):
    per = min(5, max(3, len(cells))); W = Image.new("RGB", (per * 256 + 24, 76 + (len(cells) + per - 1) // per * 356), (232, 237, 244)); d = ImageDraw.Draw(W); r = W.width - 20
    for y, t, f, c in ((26, title, 24, (16, 28, 48)), (54, sub, 14, (90, 104, 124))):
        while font(f).getlength(vis(t)) > W.width - 40: f -= 1
        d.text((r, y), vis(t), fill=c, font=font(f), anchor="rm")
    for k, (cap, im) in enumerate(cells):
        x = W.width - 256 * (k % per + 1) - 4; y = 76 + 356 * (k // per); W.paste(im, (x, y)); d.rectangle((x - 1, y - 1, x + 240, y + 320), outline=(180, 190, 204)); f = 15
        while font(f).getlength(vis(cap)) > 244 and f > 9: f -= 1
        d.text((x + 120, y + 336), vis(cap), fill=(16, 28, 48), font=font(f), anchor="mm")
    W.save(path)


def build(res, jobs, names, out, big):
    files, problems, notes = [], [], []; same = []
    pics = {j: [open(os.path.join(res[j]["dir"], s["file"]), "rb").read() for s in res[j]["shots"]] for j in jobs}
    for x, m in jobs:                                              # a version without light / dark: one set is enough
        if m == "dark" and pics.get((x, "light")) and pics[(x, "light")] == pics[(x, "dark")]: same.append(x)
    if same: notes.append("בהיר וכהה זהים, מוצג פעם אחת: " + ", ".join(names[x] for x in same))
    n = 0
    for m in ("light", "dark"):
        for kind in ("system", "apps"):
            cells = []
            for x, mm in jobs:
                if mm != m or (x == "system") != (kind == "system") or (m == "dark" and x in same): continue
                for k, s in enumerate(res[(x, m)]["shots"]):
                    im = Image.open(os.path.join(res[(x, m)]["dir"], s["file"])).convert("RGB"); cap = s["caption"] if x == "system" else names[x] + ": " + s["caption"]
                    d = "מסכים/" + MODE[m]; os.makedirs(os.path.join(out, d), exist_ok=True); f = "%s/%s %02d.png" % (d, names[x], k + 1); im.save(os.path.join(out, f)); files.append(f); cells.append((cap, im))
            if cells:
                n += 1; t = "%s - %s" % (MODE[m], "תפריטים" if kind == "system" else "אפליקציות"); f = "%d - %s.png" % (n, t); sheet(os.path.join(out, f), t + (" - טקסט גדול" if big and kind == "apps" else ""), SUB[kind], cells); files.insert(n - 1, f)
    for x, m in jobs:
        r = res[(x, m)]; w = "%s, %s: " % (names[x], MODE[m])
        if r.get("error"): problems.append(w + r["error"])
        if r.get("note"): notes.append(w + r["note"])
        for s in r["shots"]:
            if s["blank"]: problems.append(w + "מסך ריק: " + s["caption"])
            if s.get("dup") and m == jobs[0][1]: problems.append("%s: שורות כפולות: %s" % (s["caption"], ", ".join(s["dup"])))
            if s["cut"]: notes.append(w + "טקסט נחתך ב'%s': %s" % (s["caption"], " | ".join(dict.fromkeys(s["cut"]))[:120]))
    return files, problems, notes
