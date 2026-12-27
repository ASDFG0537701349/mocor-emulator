"""Fonts and right-to-left text for the pictures."""
import os, re
from PIL import ImageFont
FN = next((f for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf") if os.path.exists(f)), None)
if not FN: raise SystemExit("לא נמצא פונט עם עברית")
_f = {}
def font(n):
    n = max(9, int(n))
    if n not in _f: _f[n] = ImageFont.truetype(FN, n)
    return _f[n]
heb = lambda c: "\u0590" <= c <= "\u05ff"
def vis(t):
    """logical -> visual order (good enough for menu texts)"""
    t = "".join(c for c in t if not "\u0591" <= c <= "\u05c7" or c == "\u05be")
    if not any(heb(c) for c in t): return t
    r = re.findall(r'[\u0590-\u05ff\s"\'״׳,.:;!?()\-–•]+|[+*#]?[A-Za-z0-9](?:[^\u0590-\u05ff]*[A-Za-z0-9%])?|.', t) or [t]
    return "".join("".join({"(": ")", ")": "("}.get(c, c) for c in reversed(x)) if any(heb(c) for c in x) or not re.search("[A-Za-z0-9]", x) else x for x in reversed(r))
