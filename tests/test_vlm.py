"""Envoie chaque photo de tests/photos/ au backend et affiche la réponse et la latence.

Usage (backend lancé, depuis la racine du dépôt) :
    backend/.venv/Scripts/python tests/test_vlm.py
    backend/.venv/Scripts/python tests/test_vlm.py --question "شنوة فما قدّامي؟" --language derja
    backend/.venv/Scripts/python tests/test_vlm.py --url http://192.168.1.6:8000

Question par photo : si « salle.txt » existe à côté de « salle.jpg », son contenu
remplace --question pour cette photo. Sans question : description de la scène.
"""
import argparse
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.frame import check_frame, decode_image  # noqa: E402  (scores de netteté, pour calibrer)

PHOTOS = ROOT / "tests" / "photos"
EXTENSIONS = {".jpg", ".jpeg", ".png"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--question", default=None, help="question envoyée avec chaque photo")
    parser.add_argument("--language", default="derja", choices=["derja", "ar", "fr"])
    args = parser.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # affichage de l'arabe dans le terminal Windows

    health = httpx.get(f"{args.url}/api/health", timeout=5).json()
    print(f"Backend {health['version']} — {'MODE MAQUETTE' if health['mock_mode'] else 'mode réel'}\n")

    photos = sorted(p for p in PHOTOS.iterdir() if p.suffix.lower() in EXTENSIONS)
    if not photos:
        sys.exit(f"Aucune photo dans {PHOTOS}")

    latencies = []
    for photo in photos:
        data = photo.read_bytes()
        sidecar = photo.with_suffix(".txt")
        question = sidecar.read_text(encoding="utf-8").strip() if sidecar.exists() else args.question

        check = check_frame(decode_image(data))
        form = {"language": args.language, "camera_source": "phone"}
        if question:
            form["question"] = question
        mime = "image/png" if photo.suffix.lower() == ".png" else "image/jpeg"
        try:
            res = httpx.post(f"{args.url}/api/assistant/ask", data=form,
                             files={"image": (photo.name, data, mime)}, timeout=60)
        except httpx.HTTPError as exc:
            print(f"■ {photo.name} — ERREUR RÉSEAU : {exc}\n")
            continue

        print(f"■ {photo.name}  (netteté={check.blur_score:.0f}, luminosité={check.brightness:.0f})")
        print(f"  question : {question or '(aucune : description)'}")
        if res.status_code != 200:
            print(f"  HTTP {res.status_code} : {res.text}\n")
            continue
        d = res.json()
        print(f"  intent={d['intent']}  langue={d['language']}  frame_ok={d['frame_ok']}  success={d['success']}")
        print(f"  voix    : {d['spoken_response']}")
        print(f"  écran   : {d['display_text']}")
        if d.get("uncertainty"):
            print(f"  doute   : {d['uncertainty']}")
        if d.get("hazard"):
            print(f"  DANGER  : {d['hazard']}")
        for o in d["objects"]:
            print(f"  objet   : {o['label']} à {o['clock_position']} h, {o['proximity']} ({o['confidence']:.2f})")
        print(f"  latence : {d['latency_ms']} ms  {d['latency_steps']}\n")
        latencies.append(d["latency_ms"])

    if latencies:
        print(f"{len(latencies)} photos — latence moyenne {sum(latencies) / len(latencies):.0f} ms, "
              f"max {max(latencies)} ms (objectif description < 4000 ms)")


if __name__ == "__main__":
    main()
