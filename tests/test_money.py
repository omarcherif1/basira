"""Reconnaissance des billets en dinars sur de vraies photos : précision, latence, appels Groq.

Photos dans tests/money/ (jamais commitées), chacune avec sa fiche JSON du même nom :
    table.jpg + table.json   {"total": 30, "billets": [20, 10]}
    vide.jpg  + vide.json    {"total": 0, "billets": []}
(À défaut de fiche, le nom du fichier : « 20+10_table.jpg », « 0_porte-monnaie.jpg ».)

    backend/.venv/Scripts/python -X utf8 tests/test_money.py [--dir tests/money] [--pause 30]

Pas besoin de lancer le serveur : l'application tourne dans ce processus, avec la vraie configuration.
Chaque photo passe par /api/assistant/ask avec « قدّاش عندي فلوس؟ ». Une photo est « juste » si les
billets sûrs sont exactement les bons et qu'aucun n'est annoncé « pas sûr ». Le script compte aussi les
appels Groq (même compteur que les lignes perf) : 0 attendu dès qu'un billet est trouvé en local.
"""
import argparse
import json
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

from test_errors import setup  # noqa: F401  (change de dossier vers backend/, chemins du dépôt)

from fastapi.testclient import TestClient  # noqa: E402

from app import clients  # noqa: E402
from app.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parent
QUESTION = "قدّاش عندي فلوس؟"  # « chhal 3andi flous ? »


def expected_notes(photo: Path) -> list[int] | None:
    sheet = photo.with_suffix(".json")
    if sheet.exists():
        data = json.loads(sheet.read_text(encoding="utf-8"))
        notes = sorted(int(v) for v in data.get("billets", []))
        if "total" in data and sum(notes) != data["total"]:
            print(f"ATTENTION {sheet.name} : total {data['total']} ≠ somme des billets {sum(notes)}")
        return notes
    head = photo.name.split("_", 1)[0]
    try:
        return [] if head == "0" else sorted(int(v) for v in head.split("+"))
    except ValueError:
        return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dir", default=str(ROOT / "money"))
    parser.add_argument("--pause", type=float, default=30,
                        help="secondes après une photo qui a appelé Groq (quota : 8 000 tokens/min)")
    args = parser.parse_args()

    photos = sorted(p for p in Path(args.dir).glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if not photos:
        sys.exit(f"Aucune photo dans {args.dir} : ajouter photo.jpg + photo.json {{\"total\": 30, \"billets\": [20, 10]}}.")

    groq: list[str] = []
    real_count = clients._count
    clients._count = lambda kind, tokens=0: (groq.append(kind), real_count(kind, tokens))

    rows, model_ms, total_ms = [], [], []
    with TestClient(app) as client:
        for photo in photos:
            expected = expected_notes(photo)
            if expected is None:
                print(f"IGNORÉE {photo.name} : ni fiche .json ni nom du type 20+10_table.jpg")
                continue
            before = groq.count("vlm")
            r = client.post("/api/assistant/ask", data={"question": QUESTION, "language": "derja"},
                            files={"image": (photo.name, photo.read_bytes(), "image/jpeg")})
            r.raise_for_status()
            j = r.json()
            calls = groq.count("vlm") - before
            money = j.get("money") or {}
            got = sorted(money.get("notes") or [])
            unsure = money.get("unsure", 0)
            ok = got == expected and unsure == 0
            steps = j.get("latency_steps") or {}
            if "money_model" in steps:
                model_ms.append(steps["money_model"])
            total_ms.append(j["latency_ms"])
            rows.append((expected, got, ok, calls))
            print(f"{'OK' if ok else 'KO'}  {photo.name:28} attendu={expected} reconnu={got} pas_sûr={unsure} "
                  f"modèle={steps.get('money_model', '-')} ms total={j['latency_ms']} ms appels_groq={calls}")
            print(f"      voix : {j['spoken_response']}")
            if calls:
                time.sleep(args.pause)
    clients._count = real_count

    if not rows:
        return
    expected_total = sum(len(e) for e, *_ in rows)
    found = sum(sum((Counter(e) & Counter(g)).values()) for e, g, *_ in rows)
    announced = sum(len(g) for _, g, *_ in rows)
    local = [c for e, g, ok, c in rows if g]  # photos où des billets ont été trouvés
    print(f"\nPhotos justes : {sum(r[2] for r in rows)}/{len(rows)}")
    print(f"Billets retrouvés (rappel) : {found}/{expected_total}"
          f" ; billets annoncés justes (précision) : {found}/{announced}")
    if model_ms:
        print(f"Latence du modèle billets (processeur) : médiane {statistics.median(model_ms):.0f} ms "
              f"(min {min(model_ms)}, max {max(model_ms)}) ; réponse complète : médiane {statistics.median(total_ms):.0f} ms")
    print(f"Appels Groq quand des billets sont trouvés en local : {sum(local)} (attendu : 0)")


if __name__ == "__main__":
    main()
