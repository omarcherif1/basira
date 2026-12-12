"""Latence de chaque intention du routeur, sur le vrai serveur (photo de tests/photos/, même session).

    backend/.venv/Scripts/python -X utf8 tests/test_intents.py [--pause 30]

Une question par intention : générale, billets, lecture, description du lieu, puis « عاود » (sans modèle).
Temps mesurés côté client : première phrase prête (flux) et réponse complète.
"""
import argparse
import json
import pathlib
import time
import uuid

import httpx

ROOT = pathlib.Path(__file__).parent
QUESTIONS = [("général", "شنوّة فمّا قدّامي؟"), ("billets", "قدّاش عندي فلوس؟"), ("lecture", "اقرالي شنوّة مكتوب"),
             ("lieu", "وصفلي البلاصة"), ("répète", "عاود")]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--pause", type=float, default=30, help="secondes entre deux appels au modèle (quota Groq)")
    args = parser.parse_args()
    photo = next(p for p in sorted((ROOT / "photos").iterdir()) if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    session = uuid.uuid4().hex
    with httpx.Client(timeout=60) as client:
        for i, (name, question) in enumerate(QUESTIONS):
            if i and name != "répète":
                time.sleep(args.pause)
            t0 = time.perf_counter()
            first_ms, final = None, None
            with client.stream("POST", f"{args.url}/api/assistant/ask/stream",
                               files={"image": (photo.name, photo.read_bytes(), "image/jpeg")},
                               data={"question": question, "language": "derja", "session_id": session}) as res:
                res.raise_for_status()
                for line in res.iter_lines():
                    if not line:
                        continue
                    event = json.loads(line)
                    if event["type"] == "sentence" and first_ms is None:
                        first_ms = round((time.perf_counter() - t0) * 1000)
                    elif event["type"] == "final":
                        final = event["response"]
            total_ms = round((time.perf_counter() - t0) * 1000)
            steps = final["latency_steps"]
            print(f"{name:8} intent={final['intent']!s:9} première phrase {first_ms or total_ms:5} ms, "
                  f"totale {total_ms:5} ms (routeur {steps.get('route', '-')} ms, modèle {steps.get('vlm', 0)} ms)"
                  f"\n         « {final['spoken_response']} »")


if __name__ == "__main__":
    main()
