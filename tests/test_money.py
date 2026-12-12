"""Mesure la reconnaissance des billets en dinars sur de vraies photos.

Photos dans tests/money/ (jamais commitées). Le NOM du fichier donne la bonne réponse,
avant le premier « _ » : les valeurs des billets séparées par « + », ou 0 s'il n'y a aucun billet.

    20+10_table.jpg     -> un billet de 20 et un de 10 (total 30)
    50_plie.jpg         -> un billet de 50 (plié)
    0_porte-monnaie.jpg -> aucun billet

Lancer depuis la racine du dépôt (backend démarré) :

    backend/.venv/Scripts/python tests/test_money.py [--url http://127.0.0.1:8000] [--pause 25]

Une photo est « juste » si les billets reconnus avec certitude sont exactement les bons.
Un billet annoncé « pas sûr » n'est pas une erreur grave (le modèle demande de le retourner),
mais la photo ne compte pas comme juste.
"""
import argparse
import sys
import time
from collections import Counter
from pathlib import Path

import httpx

PHOTOS = Path(__file__).parent / "money"
QUESTION = "قدّاش عندي فلوس؟"  # « chhal 3andi flous ? »


def expected_notes(name: str) -> list[int] | None:
    head = name.split("_", 1)[0]
    try:
        return [] if head == "0" else sorted(int(v) for v in head.split("+"))
    except ValueError:
        return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--dir", default=str(PHOTOS), help="dossier des photos (défaut : tests/money)")
    parser.add_argument("--pause", type=float, default=25, help="secondes entre deux photos (quota gratuit Groq)")
    args = parser.parse_args()

    folder = Path(args.dir)
    photos = sorted(p for p in folder.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if not photos:
        sys.exit(f"Aucune photo dans {folder}. Nommer les fichiers comme 20+10_table.jpg (voir l'en-tête du script).")

    rows, latencies = [], []
    with httpx.Client(timeout=60) as client:
        for i, photo in enumerate(photos):
            expected = expected_notes(photo.name)
            if expected is None:
                print(f"IGNORÉE {photo.name} : nom sans réponse attendue (ex. 20+10_table.jpg)")
                continue
            with photo.open("rb") as f:
                r = client.post(f"{args.url}/api/assistant/ask",
                                files={"image": (photo.name, f, "image/jpeg")},
                                data={"question": QUESTION, "language": "derja"})
            r.raise_for_status()
            j = r.json()
            money = j.get("money") or {}
            got = sorted(money.get("notes") or [])
            unsure = money.get("unsure", 0)
            ok = got == expected and unsure == 0
            latencies.append(j["latency_ms"])
            rows.append((photo.name, expected, got, unsure, ok))
            print(f"{'OK ' if ok else 'KO '} {photo.name:30} attendu={expected} reconnu={got} pas_sûr={unsure} "
                  f"intent={j.get('intent')} frame_ok={j.get('frame_ok')} {j['latency_ms']} ms")
            print(f"      voix : {j['spoken_response']}")
            if i < len(photos) - 1:
                time.sleep(args.pause)

    if not rows:
        return
    good = sum(r[4] for r in rows)
    # Précision par billet : billets attendus retrouvés (multiensemble) / billets attendus.
    expected_total = sum(len(r[1]) for r in rows)
    found = sum(sum((Counter(r[1]) & Counter(r[2])).values()) for r in rows)
    wrong = sum(sum((Counter(r[2]) - Counter(r[1])).values()) for r in rows)
    print("\n=== Résultats ===")
    print(f"Photos justes        : {good}/{len(rows)} ({100 * good / len(rows):.0f} %)")
    if expected_total:
        print(f"Billets retrouvés    : {found}/{expected_total} ({100 * found / expected_total:.0f} %)")
    print(f"Billets inventés/faux: {wrong}")
    print(f"Billets « pas sûr »  : {sum(r[3] for r in rows)}")
    print(f"Latence serveur      : moyenne {sum(latencies) / len(latencies):.0f} ms, max {max(latencies)} ms")


if __name__ == "__main__":
    main()
