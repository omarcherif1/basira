"""Filet de sécurité « lettres arabes seulement » de la réponse parlée (sans serveur ni quota).

    backend/.venv/Scripts/python -X utf8 tests/test_arabic.py
"""
import logging
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
logging.disable(logging.WARNING)

from app.assistant import arabic_letters_only  # noqa: E402

CASES = [  # (texte du modèle, langue, texte lu attendu)
    # mot latin qui double sa traduction : retiré
    ("مكتوب عليها خروج SORTIE، والسهم على ساعة 3.", "derja", "مكتوب عليها خروج، والسهم على ساعة 3."),
    ("مكتوب عليها خروج و SORTIE، والسهم يشير لليمين.", "derja", "مكتوب عليها خروج، والسهم يشير لليمين."),
    ("قاعات التطبيق. و logo ISRP.", "derja", "قاعات التطبيق."),
    ("قاعة التكوين Salle de formation n° 3 على ساعة 1.", "ar", "قاعة التكوين على ساعة 1."),
    # mot latin qui est le seul texte lu : gardé
    ("اللافتة مكتوب عليها «SORTIE»، على ساعة 12.", "derja", "اللافتة مكتوب عليها «SORTIE»، على ساعة 12."),
    ("مكتوب عليها: Salle de formation n° 3، قاعة التكوين.", "derja", "مكتوب عليها: Salle de formation n° 3، قاعة التكوين."),
    ("SORTIE.", "derja", "SORTIE."),
    # rien à faire
    ("مكتوب عليها سورتي، يعني خروج.", "derja", "مكتوب عليها سورتي، يعني خروج."),
    ("Il y a une porte à 12 h.", "fr", "Il y a une porte à 12 h."),
]


def main():
    failures = 0
    for text, language, expected in CASES:
        got = arabic_letters_only(text, language)
        ok = got == expected
        failures += not ok
        print(f"{'OK' if ok else 'KO'}  « {text} »" + ("" if ok else f"\n    obtenu  « {got} »\n    attendu « {expected} »"))
    print(f"\n{len(CASES) - failures}/{len(CASES)} cas conformes")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
