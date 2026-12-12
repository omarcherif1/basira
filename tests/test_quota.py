"""Protection du quota Groq, sans consommer de quota (faux serveur Groq local de test_errors.py).

    backend/.venv/Scripts/python -X utf8 tests/test_quota.py

1. Trois questions en même temps : une seule requête au modèle à la fois, la 2e attend dans la file,
   la 3e reçoit tout de suite « استنى شوية وعاود ».
2. Les boucles automatiques (/api/context/tick, /api/guide/tick) n'appellent jamais le modèle.
3. Les compteurs groq_*_1min des lignes perf suivent les appels.
"""
import sys
import threading
import time

from test_errors import BUSY, PHOTO, FakeGroq, active, ask, hits, setup  # change aussi de dossier (backend/)

from http.server import ThreadingHTTPServer  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from app import clients  # noqa: E402
from app.main import app  # noqa: E402


def check(name: str, ok: bool, detail: str = "") -> bool:
    print(f"{'OK' if ok else 'KO'}  {name:58} {detail}")
    return ok


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeGroq)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fake = f"http://127.0.0.1:{server.server_port}"
    results = []

    with TestClient(app) as client:
        # 1. Trois questions simultanées sur un modèle qui répond en 2 s.
        setup(VLM_BASE_URL=f"{fake}/occupe/v1")
        answers: list[tuple[float, dict, float]] = []
        lock = threading.Lock()

        def one(delay: float):
            time.sleep(delay)  # ordre d'arrivée fixé : 0, 0,3 s, 0,6 s
            answer, seconds = ask(client)
            with lock:
                answers.append((delay, answer, seconds))

        threads = [threading.Thread(target=one, args=(d,)) for d in (0, 0.3, 0.6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        answers.sort(key=lambda a: a[0])
        (_, a1, s1), (_, a2, s2), (_, a3, s3) = answers
        results.append(check("jamais plus d'une requête au modèle en même temps", active["max"] == 1,
                             f"max simultané = {active['max']}, appels = {hits.get('occupe')}"))
        results.append(check("1re question : réponse normale", a1["success"], f"{s1:.1f} s"))
        results.append(check("2e question : attend la 1re dans la file, puis répond",
                             a2["success"] and a2["latency_steps"].get("vlm_queue", 0) > 1000,
                             f"{s2:.1f} s, file {a2['latency_steps'].get('vlm_queue')} ms"))
        results.append(check("3e question : file pleine -> « استنى شوية وعاود » tout de suite",
                             not a3["success"] and a3["spoken_response"] == BUSY and s3 < 1, f"{s3:.1f} s"))

        # 2. Boucles automatiques : aucun appel au modèle, même avec un faux Groq prêt à répondre.
        setup(VLM_BASE_URL=f"{fake}/boucle/v1")
        before = clients.last_minute()["groq_vlm_1min"]
        files = {"image": ("photo.jpg", PHOTO, "image/jpeg")}
        for _ in range(5):
            assert client.post("/api/context/tick", files=files, data={"language": "derja"}).status_code == 200
            res = client.post("/api/guide/tick", files=files, data={"target": "door", "name": "الباب"})
            assert res.status_code in (200, 503), res.status_code  # 503 : détecteur non installé
        after = clients.last_minute()["groq_vlm_1min"]
        results.append(check("context/tick et guide/tick (5 fois chacun) : 0 appel au modèle",
                             hits.get("boucle", 0) == 0 and after == before,
                             f"appels = {hits.get('boucle', 0)}, compteur {before} -> {after}"))

        # 3. Compteurs de la dernière minute (ceux des lignes perf).
        counts = clients.last_minute()
        results.append(check("compteurs groq_*_1min des lignes perf", counts["groq_vlm_1min"] == 2,
                             str(counts)))
    setup()
    server.shutdown()
    print(f"\n{sum(results)}/{len(results)} vérifications conformes")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
