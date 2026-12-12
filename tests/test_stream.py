"""Temps jusqu'à la première phrase, mesuré depuis le « relâchement » (envoi de la question) :

- ask      : /api/assistant/ask, photo jointe à la question (sans flux) ;
- stream   : /api/assistant/ask/stream, photo jointe à la question ;
- prefetch : photo envoyée avant (/api/assistant/frame, comme pendant que la personne parle),
             puis /api/assistant/ask/stream avec le request_id seulement.

    backend/.venv/Scripts/python -X utf8 tests/test_stream.py [--modes stream,prefetch] [--runs 3] [--photo x.jpg]

Le serveur doit tourner. Chaque appel consomme le quota Groq (~3 000 tokens) : pause entre les appels.
Rien n'est affiché du contenu des réponses, seulement les temps et le nombre de phrases.
"""
import argparse
import json
import pathlib
import statistics
import time
import uuid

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


def ask_stream(client: httpx.Client, url: str, photo: bytes, prefetch: bool = False) -> dict:
    data = {"question": QUESTION, "language": "derja"}
    files = {"image": ("photo.jpg", photo, "image/jpeg")}
    if prefetch:
        data["request_id"] = uuid.uuid4().hex
        client.post(f"{url}/api/assistant/frame", files=files, data={"request_id": data["request_id"]}).raise_for_status()
        files = None
    t0 = time.perf_counter()
    first_ms, sentences, final = None, [], None
    with client.stream("POST", f"{url}/api/assistant/ask/stream", files=files, data=data) as res:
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
    parser.add_argument("--modes", default="stream,prefetch", help="parmi ask, stream, prefetch")
    parser.add_argument("--pause", type=float, default=25, help="secondes entre deux appels (quota Groq)")
    args = parser.parse_args()
    photo_path = pathlib.Path(args.photo) if args.photo else next((ROOT / "photos").glob("*.jp*g"))
    photo = photo_path.read_bytes()

    modes = {"ask": ask, "stream": ask_stream, "prefetch": lambda *a: ask_stream(*a, prefetch=True)}
    results = {name: [] for name in args.modes.split(",")}
    with httpx.Client(timeout=60) as client:
        for i in range(args.runs):
            for j, name in enumerate(results):
                if i or j:
                    time.sleep(args.pause)
                r = modes[name](client, args.url, photo)
                results[name].append(r)
                print(f"{name:6} essai {i + 1} : {r}")

    print("\nMédianes (ms) depuis l'envoi de la question : première phrase / réponse complète")
    for name, rs in results.items():
        print(f"  {name:6} {statistics.median(r['first_ms'] for r in rs):>6} / "
              f"{statistics.median(r['total_ms'] for r in rs):>6}")


if __name__ == "__main__":
    main()
