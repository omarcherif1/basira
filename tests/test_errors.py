"""Cas d'erreur du backend : chaque panne doit finir par la phrase de secours en derja, dans les délais
(« استنى شوية وعاود » quand le quota Groq est atteint).

    cd backend && .venv/Scripts/python -X utf8 ../tests/test_errors.py

Ne consomme pas de quota : clé invalide (refusée par Groq avant tout calcul), réseau coupé,
et un faux serveur Groq local pour les délais dépassés, les 429 et les réponses coupées.
"""
import json
import os
import pathlib
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "backend"))
os.chdir(pathlib.Path(__file__).resolve().parent.parent / "backend")  # fichiers du détecteur (sinon retéléchargés)

from fastapi.testclient import TestClient  # noqa: E402

from app import config, stt, vlm  # noqa: E402
from app.main import app  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent
PHOTO = next((ROOT / "photos").glob("*.jp*g")).read_bytes()  # une photo bien cadrée (sinon pas d'appel au VLM)
FALLBACK = "صار مشكل توّا، عاود بعد شوية."
BUSY = "استنى شوية وعاود."
REAL = {"VLM_BASE_URL": config.VLM_BASE_URL, "VLM_API_KEY": config.VLM_API_KEY,
        "STT_BASE_URL": config.STT_BASE_URL, "STT_API_KEY": config.STT_API_KEY}

hits: dict[str, int] = {}
active = {"now": 0, "max": 0}  # requêtes en cours au faux serveur (au plus 1 attendue : VLM_GATE)
active_lock = threading.Lock()


def completion(content: str, finish: str = "stop") -> bytes:
    return json.dumps({
        "id": "x", "object": "chat.completion", "created": 0, "model": "faux",
        "choices": [{"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": finish}],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }).encode()


OK_JSON = json.dumps({"language": "derja", "intent": "describe", "spoken": "فمّا طاولة قدّامك.",
                      "display": "Famma tawla 9oddemek."}, ensure_ascii=False)


class FakeGroq(BaseHTTPRequestHandler):
    """Le scénario est le premier segment de l'URL : http://127.0.0.1:PORT/<scénario>/v1/..."""

    def do_POST(self):
        self.rfile.read(int(self.headers.get("content-length") or 0))
        scenario = self.path.split("/")[1]
        n = hits[scenario] = hits.get(scenario, 0) + 1
        if scenario == "occupe":  # réponse en 2 s, en notant combien de requêtes arrivent en même temps
            with active_lock:
                active["now"] += 1
                active["max"] = max(active["max"], active["now"])
            time.sleep(2)
            with active_lock:
                active["now"] -= 1
            return self.reply(200, completion(OK_JSON))
        if scenario == "lent":
            time.sleep(15)  # plus long que VLM_TIMEOUT
            return self.reply(200, completion(OK_JSON))
        if scenario.startswith("429") and (scenario != "429-puis-ok" or n == 1):
            retry_after = scenario.split("-")[1] if scenario.count("-") == 1 else "1"
            return self.reply(429, b'{"error": {"message": "rate limit"}}', {"retry-after": retry_after})
        if scenario == "coupe-apres-spoken":
            return self.reply(200, completion(OK_JSON[:OK_JSON.index('"display"') + 12], "length"))
        if scenario == "coupe-avant-spoken":
            return self.reply(200, completion('{"language": "derja", "intent": "describe", "spoken": "فمّا', "length"))
        return self.reply(200, completion(OK_JSON))

    def reply(self, status: int, body: bytes, headers: dict | None = None):
        self.send_response(status)
        self.send_header("content-type", "application/json")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            pass  # le backend a déjà abandonné (délai dépassé) : c'est le comportement attendu

    def log_message(self, *args):
        pass


def setup(**overrides):
    # Ni Claude ni secours Gemini par défaut (même si backend/.env a leurs clés) : aucun appel réel.
    for key, value in {**REAL, "GEMINI_API_KEY": "", "ANTHROPIC_API_KEY": "", **overrides}.items():
        setattr(config, key, value)
    vlm._client = None  # recréés avec la nouvelle configuration
    vlm._backup = None
    vlm._claude = None
    stt._client = None


def ask(client: TestClient, audio: bool = False, stream: bool = False) -> tuple[dict, float]:
    files = {"image": ("photo.jpg", PHOTO, "image/jpeg")}
    data = {"language": "derja"}
    if audio:
        files["audio"] = ("q.m4a", b"0" * 4000, "audio/mp4")  # assez gros pour être envoyé à Whisper
    else:
        data["question"] = "شنوّة قدّامي؟"
    t0 = time.perf_counter()
    res = client.post("/api/assistant/ask/stream" if stream else "/api/assistant/ask", files=files, data=data)
    seconds = time.perf_counter() - t0
    assert res.status_code == 200, res.status_code
    if stream:
        events = [json.loads(line) for line in res.text.splitlines() if line]
        return next(e["response"] for e in events if e["type"] == "final"), seconds
    return res.json(), seconds


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeGroq)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    fake = f"http://127.0.0.1:{server.server_port}"
    print(f"VLM_TIMEOUT={config.VLM_TIMEOUT} s, STT_TIMEOUT={config.STT_TIMEOUT} s, connexion 3 s, 429 : 2 s max\n")

    cases = [
        # (nom, configuration, options de la requête, succès attendu, attente max en s, appels attendus au faux
        # serveur, phrase attendue en cas d'échec)
        ("clé VLM invalide (vrai Groq)", {"VLM_API_KEY": "gsk_cle_invalide"}, {}, False, 3, None),
        ("clé STT invalide (vrai Groq)", {"STT_API_KEY": "gsk_cle_invalide"}, {"audio": True}, False, 3, None),
        ("réseau coupé (connexion refusée)", {"VLM_BASE_URL": "http://127.0.0.1:9/v1"}, {}, False, 3.5, None),
        ("réseau coupé (hôte injoignable)", {"VLM_BASE_URL": "http://10.255.255.1/v1"}, {}, False, 4.5, None),
        ("délai dépassé (pas de réponse)", {"VLM_BASE_URL": f"{fake}/lent/v1"}, {}, False, config.VLM_TIMEOUT + 1.5, ("lent", 1)),
        ("délai dépassé, en streaming", {"VLM_BASE_URL": f"{fake}/lent/v1"}, {"stream": True}, False, config.VLM_TIMEOUT + 1.5, ("lent", 2)),
        ("429 deux fois (retry-after 1 s)", {"VLM_BASE_URL": f"{fake}/429-1/v1"}, {}, False, 2, ("429-1", 2), BUSY),
        ("429 (retry-after 2 s : pas d'essai)", {"VLM_BASE_URL": f"{fake}/429-2/v1"}, {}, False, 0.6, ("429-2", 1), BUSY),
        ("429 (retry-after 30 s : pas d'essai)", {"VLM_BASE_URL": f"{fake}/429-30/v1"}, {}, False, 0.6, ("429-30", 1), BUSY),
        ("429 sur la voix (STT, retry-after 5 s)", {"STT_BASE_URL": f"{fake}/429-5/v1"}, {"audio": True}, False, 0.6, ("429-5", 1), BUSY),
        ("429 puis réponse", {"VLM_BASE_URL": f"{fake}/429-puis-ok/v1"}, {}, True, 2, ("429-puis-ok", 2)),
        ("JSON coupé après spoken", {"VLM_BASE_URL": f"{fake}/coupe-apres-spoken/v1"}, {}, True, 1, None),
        ("JSON coupé avant la fin de spoken", {"VLM_BASE_URL": f"{fake}/coupe-avant-spoken/v1"}, {}, False, 1, None),
        # Secours Gemini (faux serveur aussi) quand Groq est saturé ou injoignable.
        ("429 -> secours répond", {"VLM_BASE_URL": f"{fake}/429-30/v1", "GEMINI_API_KEY": "test",
                                   "BACKUP_VLM_BASE_URL": f"{fake}/secours/v1"}, {}, True, 1, ("secours", 1)),
        ("429 -> secours en 429 aussi", {"VLM_BASE_URL": f"{fake}/429-30/v1", "GEMINI_API_KEY": "test",
                                         "BACKUP_VLM_BASE_URL": f"{fake}/429-31/v1"}, {}, False, 1, ("429-31", 1), BUSY),
        ("réseau coupé -> secours répond", {"VLM_BASE_URL": "http://127.0.0.1:9/v1", "GEMINI_API_KEY": "test",
                                            "BACKUP_VLM_BASE_URL": f"{fake}/secours/v1"}, {}, True, 3.5, ("secours", 2)),
        # Claude principal (si sa clé est là) : injoignable -> Groq répond.
        ("Claude injoignable -> Groq répond", {"ANTHROPIC_API_KEY": "test", "CLAUDE_BASE_URL": "http://127.0.0.1:9",
                                               "VLM_BASE_URL": f"{fake}/secours/v1"}, {}, True, 3.5, ("secours", 3)),
    ]
    failures = 0
    with TestClient(app) as client:
        for name, overrides, options, expect_success, max_s, expected_hits, *phrase in cases:
            setup(**overrides)
            answer, seconds = ask(client, **options)
            ok = answer["success"] == expect_success and seconds <= max_s
            expected = phrase[0] if phrase else FALLBACK
            ok = ok and (answer["spoken_response"] == expected if not expect_success else "{" not in answer["spoken_response"])
            if expected_hits:
                ok = ok and hits.get(expected_hits[0]) == expected_hits[1]
            failures += not ok
            print(f"{'OK' if ok else 'KO'}  {name:36} {seconds:5.1f} s  success={answer['success']}  "
                  f"« {answer['spoken_response']} »")
    setup()
    server.shutdown()
    print(f"\n{len(cases) - failures}/{len(cases)} cas conformes")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
