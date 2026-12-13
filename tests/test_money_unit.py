"""Money Agent sans photo réelle ni quota : classes, doublons, billets sûrs, phrases, et routage sans Groq.

    backend/.venv/Scripts/python -X utf8 tests/test_money_unit.py
"""
import sys
import threading
from http.server import ThreadingHTTPServer

import numpy as np

from test_errors import PHOTO, FakeGroq, hits, setup  # change aussi de dossier (backend/)

from fastapi.testclient import TestClient  # noqa: E402

from app import clients, money  # noqa: E402
from app.main import app  # noqa: E402

NAMES = money.class_names()  # ml/billets/classes.txt
W, H = 1000, 800
results = []


def check(name: str, ok: bool, detail: str = ""):
    results.append(ok)
    print(f"{'OK' if ok else 'KO'}  {name:62} {detail}")


def notes(*boxes):
    """boxes : (x1, y1, x2, y2, confiance, valeur)."""
    arr = np.array([b[:4] for b in boxes], dtype=float)
    confs = np.array([b[4] for b in boxes], dtype=float)
    classes = np.array([NAMES.index(str(b[5])) for b in boxes])
    return money.notes_from(arr, confs, classes, W, H, NAMES)


def main():
    # 1. Classes du modèle -> dinars
    check("classes.txt = 10, 20, 5, 50", NAMES == ["10", "20", "5", "50"], str(NAMES))
    check("value_of sur chaque classe", [money.value_of(n) for n in NAMES] == [10, 20, 5, 50])
    check("value_of tolère « 20 TND », « tnd_50 », « 5 dinars »",
          [money.value_of(n) for n in ("20 TND", "tnd_50", "5 dinars")] == [20, 50, 5])
    try:
        money.value_of("100")
        check("value_of refuse une classe inconnue", False)
    except ValueError:
        check("value_of refuse une classe inconnue", True)

    # 2. Doublons : même billet vu comme 20 et comme 10 -> un seul billet, le plus sûr
    n = notes((100, 100, 500, 400, 0.9, 20), (110, 105, 505, 395, 0.5, 10))
    check("NMS sans classe : un billet compté une seule fois", [x["value"] for x in n] == [20], str(n))
    n = notes((100, 100, 400, 400, 0.9, 20), (500, 100, 800, 400, 0.8, 10))
    check("deux billets côte à côte : gardés tous les deux", sorted(x["value"] for x in n) == [10, 20])

    # 3. Billet sûr : confiance >= 0,6 et boîte loin du bord
    n = notes((0, 100, 400, 400, 0.95, 50))
    check("billet qui touche le bord : coupé, pas sûr", n[0]["cut"] and not n[0]["sure"])
    n = notes((100, 100, 400, 400, 0.55, 50))
    check("confiance 0,55 : pas sûr", not n[0]["sure"])
    n = notes((100, 100, 400, 400, 0.6, 50))
    check("confiance 0,6 au milieu : sûr", n[0]["sure"])
    n = notes((450, 350, 550, 450, 0.9, 50))
    check("petite boîte (10 % de l'image) : trop loin, pas sûr", not n[0]["sure"], f"taille {n[0]['size']:.2f}")

    # 4. Phrases
    cases = [
        (([20, 10], 0, "derja"), "عندك 30 دينار : ورقة 20 و ورقة 10."),
        (([20], 0, "derja"), "عندك ورقة 20 دينار."),
        (([20], 1, "derja"), "عندك ورقة 20 دينار. فمّا ورقة موش متأكد منها، قرّبها ولا اقلبها."),
        (([], 1, "derja"), "فمّا ورقة موش متأكد منها، قرّبها ولا اقلبها."),
        (([20, 10], 0, "fr"), "Tu as 30 dinars : un billet de 20 et un billet de 10."),
    ]
    for (sure, unsure, lang), expected in cases:
        spoken, _ = money._sentences(sure, unsure, lang)
        check(f"phrase {sure} + {unsure} pas sûr ({lang})", spoken == expected, f"« {spoken} »")
    check("langue de la réponse = langue de la question",
          [money.answer_language(t, "derja") for t in ("قدّاش عندي فلوس؟", "chhal 3andi flous", "combien j'ai d'argent ?")]
          == ["derja", "derja", "fr"])

    # 5. Routage : question d'argent -> Money Agent local, AUCUN appel Groq ; rien >= 0,4 -> secours Groq
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeGroq)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    setup(VLM_BASE_URL=f"http://127.0.0.1:{server.server_port}/billets/v1")
    groq = []
    real_count = clients._count
    clients._count = lambda kind, tokens=0: (groq.append(kind), real_count(kind, tokens))
    real_detect = money.detect
    data = {"question": "قدّاش عندي فلوس؟", "language": "derja"}
    files = {"image": ("billets.jpg", PHOTO, "image/jpeg")}
    try:
        with TestClient(app) as client:
            money.detect = lambda img, steps=None: notes((100, 100, 400, 400, 0.92, 20), (500, 100, 800, 400, 0.81, 10))
            j = client.post("/api/assistant/ask", files=files, data=data).json()
            check("billets trouvés : réponse locale, 0 appel Groq",
                  hits.get("billets", 0) == 0 and "vlm" not in groq and j["money"]["total"] == 30,
                  f"« {j['spoken_response']} » appels={hits.get('billets', 0)}")
            check("objects remplis (heure, proximité, confiance)",
                  [(o["label"], o["clock_position"]) for o in j["objects"]] == [("banknote 20 TND", 11), ("banknote 10 TND", 12)],
                  str([(o["label"], o["clock_position"], o["proximity"], o["confidence"]) for o in j["objects"]]))
            money.detect = lambda img, steps=None: notes((100, 100, 400, 400, 0.3, 20))
            j = client.post("/api/assistant/ask", files=files, data=data).json()
            check("rien >= 0,4 : secours vers le prompt dinars Groq (1 appel)", hits.get("billets", 0) == 1,
                  f"appels={hits.get('billets', 0)}")
            setup(VLM_BASE_URL="http://127.0.0.1:9/v1")  # Groq injoignable
            j = client.post("/api/assistant/ask", files=files, data=data).json()
            check("rien vu et Groq en panne : « ما نشوفش فلوس »", j["spoken_response"].startswith("ما نشوفش فلوس"),
                  f"« {j['spoken_response']} »")
    finally:
        money.detect = real_detect
        clients._count = real_count
        setup()
        server.shutdown()
    print(f"\n{sum(results)}/{len(results)} vérifications conformes")
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
