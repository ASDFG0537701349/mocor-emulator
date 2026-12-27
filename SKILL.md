---
name: mocor-emulator
description: >-
  אמולטור צילומי מסך לקושחת Mocor UMS9117 (V2000 / Uniwa, מסך 240x320): מקבל קובץ גרסה .pac ומחזיר צילומי מסך
  של האפליקציות והתפריטים, בהיר וכהה, ורשימת בעיות לפני צריבה. Screenshot emulator for Mocor PAC firmware.
  Use whenever the user gives or names a .pac / "גרסה" and wants to see how it looks: "צילומי מסך", "תראה לי את הגרסה",
  "איך זה נראה", "תריץ באמולטור", "תמונות מהתפריטים", "תבדוק את הגרסה לפני צריבה", or after building a new PAC.
---

# צילומי מסך מקובץ PAC

## Run

```bash
python3 ~/.claude/skills/mocor-emulator/scripts/shoot.py "<file.pac>"
```

Takes about 7 seconds. The PAC is only read. No device, no network. If the user did not name a file, use the newest
`.pac` in `~/Downloads/יהלומים - להעתיק/` (else in `~/Downloads`) and say which one it was.

Output folder: `~/Downloads/צילומי מסך - <name>/` with up to 4 contact sheets (`1 - …png`), single 240x320 pictures in
`מסכים/`, and `report.json`. A second run on the same PAC replaces only its own files.

| Option | Use |
|---|---|
| `--mode light\|dark\|both` | default both |
| `--big` | the "large text" setting on |
| `--only system,music,jar,reader,contacts,order` | only these screens |
| `--card DIR` | copy of a real memory card folder (`Music`, `Books`, `Games`) instead of the made-up one |
| `--keys "reader: OK SHOT DOWN OK SHOT"` | own key path in one app. Keys: `UP DOWN LEFT RIGHT OK BACK GREEN CENTER STAR HASH 0`-`9 RED`, `LONG_` prefix. `OK` = left softkey, `CENTER` = middle key |
| `--out DIR` | other output folder |

To compare two versions, run it once per file.

## Then

1. Look at every contact sheet (Read) before showing it: cut or overlapping text, wrong colours, empty screens.
2. Show the sheets to the user (`SendUserFile`, `display: "render"`, if there is such a tool; else give the paths).
3. Answer in Hebrew, short: which file, what the "בעיות" lines say, anything you saw yourself. "לא לצרוב" lines go first.
   Do not hide "לא צולם" notes.

## What is real and what is not (tell the user)

- **Apps** (music, JAR launcher, reader, contact picker, icon order): the real code of the PAC runs in Unicorn. The font is the
  computer's, so text width differs a little. The status bar is black because the system draws it.
- **System menus**: the words, icons, wallpaper, colours and SMS menu rows come from the PAC; the layout is a drawing. Call it "הדמיה".
- **Not covered**: boot, calls, sound, network, running a JAR game, memory limits, timing. "לא נמצאו בעיות" does not mean that the
  version is safe to flash. Never say that it was tested on the phone.

## Findings

| Line | Meaning |
|---|---|
| `CRC שגויה` | broken file, do not flash |
| `קריאות שגויות בקוד המותאם` | Thumb-mode calls to ARM veneers; the phone restarts when it gets there. Do not flash |
| `נעצר במסך …` under בעיות | the app's own code crashed; the pc address is in the line |
| `נעצר …` / `לא צולם` under הערות | the emulator lacks a system function, or an older layout; not proof of a bug |
| `שורות כפולות` | the same label twice in one menu |
| `טקסט נחתך` | label wider than its box with the computer's font; check it in the picture |

## Requirements and upkeep

- Python with `unicorn` and `Pillow`. On this Mac `/usr/bin/python3` has them and the script switches to it by itself.
  If they are missing it prints the install command; ask the user before installing.
- App entries are found from fixed places where the system calls them (`firmware.py`, `app_candidates`). An app that moved is still
  found. If an app exists but is reported "לא קיים", its hook address changed: update that function.
- New app: add it to `APPS`/`NAMES` in `shoot.py`, `PLAN` in `worker.py`, `app_candidates` in `firmware.py`.
- Building or patching a PAC is another skill (`unisoc-mocor-modding`); this one never writes a PAC.
