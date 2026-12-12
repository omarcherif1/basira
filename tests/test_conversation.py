"""Conversation de test sur chaque photo de tests/photos/ : description, position, « zid », « 3awed », « w ba3d ».

    backend/.venv/Scripts/python -X utf8 tests/test_conversation.py [--out resultats.json] [--pause 30]

Les questions partagent un même session_id (les 3 derniers échanges servent de contexte au modèle).
Affiche chaque réponse, sa latence, et les mots marocains / égyptiens / levantins repérés.
Chaque question consomme le quota Groq (~3 000 tokens) : pause entre les appels.
"""
import argparse
import json
import pathlib
import time
import uuid

import httpx

ROOT = pathlib.Path(__file__).parent
QUESTIONS = ["شنوّة فمّا قدّامي؟", "وين الكرسي؟", "زيد", "عاود", "و بعد؟"]
# Mots à éviter (vocabulaire non tunisien), en lettres arabes, comme dans "spoken".
NOT_TUNISIAN = ["بزاف", "كاين", "كاينة", "ديال", "دابا", "شي حاجة", "واش", "كده", "هيك", "فين", "ماشي"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--pause", type=float, default=30, help="secondes entre deux appels (quota Groq)")
    parser.add_argument("--out", default=None, help="fichier JSON où garder les réponses")
    args = parser.parse_args()

    results = []
    photos = sorted(p for p in (ROOT / "photos").iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    with httpx.Client(timeout=60) as client:
        for photo in photos:
            session = uuid.uuid4().hex
            print(f"\n=== {photo.name}")
            for i, question in enumerate(QUESTIONS):
                if results:
                    time.sleep(args.pause)
                t0 = time.perf_counter()
                res = client.post(f"{args.url}/api/assistant/ask",
                                  files={"image": (photo.name, photo.read_bytes(), "image/jpeg")},
                                  data={"question": question, "language": "derja", "session_id": session})
                res.raise_for_status()
                answer = res.json()
                ms = round((time.perf_counter() - t0) * 1000)
                bad = [w for w in NOT_TUNISIAN if w in answer["spoken_response"]]
                objects = [f"{o['label']}@{o['clock_position']}h/{o['proximity']}" for o in answer["objects"]]
                results.append({"photo": photo.name, "question": question, "spoken": answer["spoken_response"],
                                "objects": objects, "ms": ms, "not_tunisian": bad})
                print(f"Q{i + 1} « {question} » ({ms} ms)\n   « {answer['spoken_response']} »\n   objets : {objects}"
                      + (f"\n   mots non tunisiens : {bad}" if bad else ""))
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nMots non tunisiens : {sum(len(r['not_tunisian']) for r in results)} sur {len(results)} réponses")


if __name__ == "__main__":
    main()
