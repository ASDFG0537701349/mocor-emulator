# mocor-emulator

סקיל ל-Claude Code: מקבל קובץ גרסה `.pac` של טלפון Mocor UMS9117 (מסך 240x320) ומחזיר צילומי מסך של האפליקציות והתפריטים, בהיר וכהה, ורשימת בעיות.

## התקנה

```bash
git clone https://github.com/ASDFG0537701349/mocor-emulator ~/.claude/skills/mocor-emulator
python3 -m pip install --user unicorn Pillow
```

## הפעלה

```bash
python3 ~/.claude/skills/mocor-emulator/scripts/shoot.py "firmware.pac"
```

או לבקש מ-Claude: "תביא צילומי מסך מהגרסה הזו". כל האפשרויות ב-[SKILL.md](SKILL.md).

## מגבלות

- האפליקציות הן הקוד האמיתי מהקובץ, עם הפונט של המחשב. תפריטי המערכת הם הדמיה.
- "לא נמצאו בעיות" לא מבטיח שבטוח לצרוב.
- אין כאן קבצי קושחה.
