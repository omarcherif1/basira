"""Routeur d'intentions (sans LLM) : phrases en derja, arabe et français -> intention attendue.

    cd backend && .venv/Scripts/python -X utf8 ../tests/test_router.py
"""
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))

from app.router import normalize, route  # noqa: E402

CASES = {
    "repeat": ["عاود", "عاود من فضلك", "عاودلي", "3awed", "3awedli ya basira", "Répète", "répète s'il te plaît",
               "أعد", "كرّر", "encore une fois répète", "أعد من فضلك"],
    "money": ["قدّاش عندي فلوس؟", "شحال عندي دينار", "9addech 3andi flous", "chhal men dinar",
              "Combien j'ai d'argent ?", "c'est quel billet ?", "كم عندي من النقود؟", "chouf el flouss"],
    "read": ["اقرالي اللافتة", "إقرأ هذا", "شنوّة مكتوب هنا؟", "a9rali hedha", "e9ra el lafta", "تنجم تقرالي؟",
             "Lis-moi le panneau", "qu'est-ce qui est écrit ?", "akra el kteba", "3awed a9ra", "عاود اقرالي"],
    "describe": ["وصفلي البلاصة", "wasfli el blasa", "أوصف لي المكان", "décris-moi la pièce", "Où suis-je ?",
                 "وين أنا؟", "win ana", "صفلي"],
    None: ["شنوّة فمّا قدّامي؟", "وين الكرسي؟", "زيد", "و بعد؟", "fama 7ad 9oddemi?", "où est la porte ?",
           "نحب نخرج", "chnowa hedha", "c'est sous la table ?", "", None],
}


def main():
    failures = 0
    for expected, texts in CASES.items():
        for text in texts:
            got = route(text)
            if got != expected:
                failures += 1
                print(f"KO {text!r} -> {got} (attendu {expected}) [{normalize(text or '')}]")
    total = sum(len(v) for v in CASES.values())
    t0 = time.perf_counter()
    for _ in range(1000):
        for texts in CASES.values():
            for text in texts:
                route(text)
    per_call_us = (time.perf_counter() - t0) / (1000 * total) * 1e6
    print(f"{total - failures}/{total} phrases bien routées, {per_call_us:.1f} µs par phrase")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
