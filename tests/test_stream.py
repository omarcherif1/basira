"""Compare /api/assistant/ask et /api/assistant/ask/stream : temps jusqu'à la première phrase.

    backend/.venv/Scripts/python -X utf8 tests/test_stream.py [--runs 3] [--photo tests/photos/x.jpg]

Le serveur doit tourner. Chaque appel consomme le quota Groq (~3 000 tokens) : pause entre les appels.
Rien n'est affiché du contenu des réponses, seulement les temps et le nombre de phrases.
"""
import argparse
import json
import pathlib
import statistics
import time

import httpx

ROOT = pathlib.Path(__file__).parent
QUESTION = "شنوّة قدّامي؟"


def ask(client: httpx.Client, url: str, photo: bytes) -> dict:
    t0 = time.perf_counter()
    res = client.post(f"{url}/api/assistant/ask", files={"image": ("photo.jpg", photo, "image/jpeg")},
                      data={"question": QUESTION, "language": "derja"})
    res.raise_for_status()
    ms = round((time.perf_counter() - t0) * 1000)
    return {"first_ms": ms, "total_ms": ms, "server_ms": res.json()["latency_ms"]}


def ask_stream(client: httpx.Client, url: str, photo: bytes) -> dict:
    t0 = time.perf_counter()
    first_ms, sentences, final = None, [], None
    with client.stream("POST", f"{url}/api/assistant/ask/stream",
                       files={"image": ("photo.jpg", photo, "image/jpeg")},
                       data={"question": QUESTION, "language": "derja"}) as res:
        res.raise_for_status()
        for line in res.iter_lines():
            if not line:
                continue
            event = json.loads(line)
            if event["type"] == "sentence":
                first_ms = first_ms or round((time.perf_counter() - t0) * 1000)
                sentences.append(event["text"])
            elif event["type"] == "final":
                final = event["response"]
    total_ms = round((time.perf_counter() - t0) * 1000)
    same = final is not None and " ".join(sentences).split() == final["spoken_response"].split()
    return {"first_ms": first_ms or total_ms, "total_ms": total_ms, "server_ms": final and final["latency_ms"],
            "sentences": len(sentences), "same_as_final": same}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--photo", default=None)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--pause", type=float, default=25, help="secondes entre deux appels (quota Groq)")
    args = parser.parse_args()
    photo_path = pathlib.Path(args.photo) if args.photo else next((ROOT / "photos").glob("*.jp*g"))
    photo = photo_path.read_bytes()

    results = {"ask": [], "stream": []}
    with httpx.Client(timeout=60) as client:
        for i in range(args.runs):
            for name, fn in (("ask", ask), ("stream", ask_stream)):
                if i or name == "stream":
                    time.sleep(args.pause)
                r = fn(client, args.url, photo)
                results[name].append(r)
                print(f"{name:6} essai {i + 1} : {r}")

    print("\nMédianes (ms)  premier texte prêt / réponse complète")
    for name, rs in results.items():
        print(f"  {name:6} {statistics.median(r['first_ms'] for r in rs):>6} / "
              f"{statistics.median(r['total_ms'] for r in rs):>6}")


if __name__ == "__main__":
    main()
