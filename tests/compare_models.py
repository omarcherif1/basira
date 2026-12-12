"""Compare les modèles vision disponibles sur la clé (et leurs réglages) sur les photos de test.

Pour chaque photo et chaque variante : temps jusqu'à la 1re phrase (le 1er son), qualité de la derja
(mots tunisiens, mots marocains à éviter, arabizi), heures d'horloge citées, texte lu.
Appelle le modèle directement (sans serveur), avec le même prompt et les mêmes détections YOLOE
qu'en production. Ne garde rien : ni image, ni réponse sur disque.

Usage (depuis la racine du dépôt) :
    backend/.venv/Scripts/python -X utf8 tests/compare_models.py
    backend/.venv/Scripts/python -X utf8 tests/compare_models.py --photos tests/photos autre/dossier --runs 2

Fiche facultative à côté de chaque photo (« salle.json » pour « salle.jpg ») :
    {"question": "اقرالي شنوّة مكتوب", "task": "read", "clock": [1, 2], "text": ["تكوين", "17"]}
  question / task : question posée et prompt du routeur (sinon « شنوّة فمّا قدّامي؟ », prompt général) ;
  clock : heures d'horloge justes ; text : morceaux qui doivent apparaître dans la réponse lue.
"""
import argparse
import json
import logging
import os
import re
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT / "backend")  # le détecteur cherche ses fichiers ici (sinon il les retélécharge)
sys.path.insert(0, str(ROOT / "backend"))

import cv2  # noqa: E402
import httpx  # noqa: E402

from app import config, prefetch, vlm  # noqa: E402
from app.assistant import arabic_letters_only  # noqa: E402
from app.frame import resize_for_vlm  # noqa: E402
from app.router import normalize  # noqa: E402

DEFAULT_QUESTION = "شنوّة فمّا قدّامي؟"
TOKENS_PER_MIN = 6000  # quota Groq gratuit : 7 000 tokens/min, on garde une marge

# Repères de derja : tunisiens attendus, marocains à éviter (même liste que le prompt).
TUNISIAN = ["فما", "برشا", "قدامك", "قدامي", "شنوه", "توه", "موش", "متاع", "باش", "شويه", "ياسر", "بحذا", "هوني", "علي ساعه",
            "عالساعه", "قريب", "تنجم", "كان"]
MOROCCAN = ["بزاف", "كاين", "كاينه", "ديال", "دابا", "واش", "غادي", "هاد", "شي حاجه", "bzaf", "kayn", "dyal", "daba"]
KA_VERB = re.compile(r" (?:كا|كي)(?:ي|ت|ن)?[\u0621-\u064A]{2,} ")  # présent marocain : كيوجّه، كايشير
CLOCK = re.compile(r"(?:ساعه|الساعه|sa3a)\s*(\d{1,2})|(\d{1,2})\s*(?:h\b|heures?)")


def vision_models() -> list[str]:
    """Modèles de la clé qui acceptent une image (champ input_modalities de Groq)."""
    base = config.VLM_BASE_URL.rstrip("/")
    headers = {"Authorization": f"Bearer {config.VLM_API_KEY}"}
    ids = [m["id"] for m in httpx.get(f"{base}/models", headers=headers, timeout=10).json()["data"] if m.get("active")]
    found = []
    for model_id in sorted(ids):
        info = httpx.get(f"{base}/models/{model_id}", headers=headers, timeout=10).json()
        if "image" in (info.get("input_modalities") or []):
            found.append(model_id)
    print(f"{len(ids)} modèles actifs sur la clé, dont {len(found)} acceptent une image : {', '.join(found) or 'aucun'}\n")
    return found


class TokenCounter(logging.Handler):
    """Récupère les tokens que vlm.py journalise (« VLM tokens : X entrée + Y sortie »)."""

    def __init__(self):
        super().__init__()
        self.prompt = self.completion = 0

    def emit(self, record):
        if record.getMessage().startswith("VLM tokens"):
            self.prompt, self.completion = record.args


def load_cases(folders: list[str]) -> list[dict]:
    cases = []
    for folder in folders:
        for photo in sorted(Path(ROOT, folder).iterdir()):
            if photo.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            sheet = photo.with_suffix(".json")
            info = json.loads(sheet.read_text(encoding="utf-8")) if sheet.exists() else {}
            img = cv2.imread(str(photo))
            detections = []
            frame = prefetch.PreparedFrame(img=img, raw_kb=0, camera_source="phone", check=None, vlm_jpeg=None)
            from app import detector
            frame.detections = detector.detect(img, prefetch.SCENE_LABELS)
            frame.detected.set()
            if info.get("task") != "money":
                detections = prefetch.scene_objects(frame)
            cases.append({"name": photo.stem, "img": img, "question": info.get("question", DEFAULT_QUESTION),
                          "task": info.get("task"), "clock": info.get("clock", []), "text": info.get("text", []),
                          "detections": detections})
    return cases


def score(spoken: str, case: dict) -> dict:
    norm = f" {normalize(spoken)} "
    clocks = sorted({int(a or b) for a, b in CLOCK.findall(norm)})
    found = [t for t in case["text"] if normalize(t) in norm]
    return {
        "tn": sum(f" {w} " in norm for w in TUNISIAN),  # repères tunisiens distincts
        "ma": [w for w in MOROCCAN if f" {w} " in norm] + [m.strip() for m in KA_VERB.findall(norm)
                                                             if not m.strip().startswith(("كيف", "كيما", "كي "))],
        "latin": bool(re.search(r"[A-Za-z]{3,}", spoken)),
        "sentences": len([s for s in re.split(r"[.!?؟…]+", spoken) if s.strip()]),
        "clocks": clocks,
        "clock_ok": None if not case["clock"] else bool(clocks) and all(c in case["clock"] for c in clocks),
        "read": None if not case["text"] else f"{len(found)}/{len(case['text'])}",
    }


def run_one(case: dict, variant: dict, counter: TokenCounter) -> dict:
    config.VLM_MODEL = variant["model"]
    config.VLM_REASONING_EFFORT = variant["reasoning"]
    config.VLM_MAX_TOKENS = variant["max_tokens"]
    jpeg = resize_for_vlm(case["img"], variant["size"])
    first = []
    counter.prompt = counter.completion = 0
    start = time.perf_counter()
    try:
        answer = vlm.ask_vlm(jpeg, case["question"], "derja", detections=case["detections"], task=case["task"],
                             on_sentence=lambda s, lang: first or first.append(time.perf_counter()))
        error = None
    except Exception as exc:  # quota, délai… : noté dans le tableau
        answer, error = {"spoken": ""}, type(exc).__name__
    total = time.perf_counter() - start
    raw = answer.get("spoken") or ""
    spoken = arabic_letters_only(raw, answer.get("language") or "derja")  # ce que la voix lit vraiment
    return {"first_ms": round((first[0] - start) * 1000) if first else None, "total_ms": round(total * 1000),
            "tokens_in": counter.prompt, "tokens_out": counter.completion, "spoken": spoken,
            "display": answer.get("display"), "raw": raw if raw != spoken else None, "error": error,
            **score(spoken, case)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--photos", nargs="+", default=["tests/photos"])
    parser.add_argument("--runs", type=int, default=1, help="passages par photo et variante (latence médiane)")
    parser.add_argument("--sizes", nargs="+", type=int, default=[1024, 768, 1280])
    parser.add_argument("--no-reasoning-variant", action="store_true", help="ne pas tester le mode raisonnement")
    args = parser.parse_args()

    logging.basicConfig(level=logging.WARNING)
    counter = TokenCounter()
    logging.getLogger("basira").addHandler(counter)
    logging.getLogger("basira").setLevel(logging.INFO)
    config.VLM_TIMEOUT = 30  # le mode raisonnement peut dépasser 10 s : on mesure au lieu de couper

    variants = []
    for model in vision_models():
        for size in args.sizes:
            variants.append({"name": f"{model.split('/')[-1]} {size}px", "model": model, "size": size,
                             "reasoning": "none", "max_tokens": config.VLM_MAX_TOKENS})
        if not args.no_reasoning_variant:
            variants.append({"name": f"{model.split('/')[-1]} 1024px raisonnement", "model": model, "size": 1024,
                             "reasoning": "default", "max_tokens": 2500})
    cases = load_cases(args.photos)
    print(f"{len(cases)} photos × {len(variants)} variantes × {args.runs} passage(s)\n")

    results = {v["name"]: [] for v in variants}
    for run in range(args.runs):
        for case in cases:
            for variant in variants:
                r = run_one(case, variant, counter)
                r["case"] = case["name"]
                results[variant["name"]].append(r)
                flags = f"tn={r['tn']} ma={r['ma'] or '-'} latin={'oui' if r['latin'] else 'non'} " \
                        f"phrases={r['sentences']} heures={r['clocks']} ok={r['clock_ok']} lu={r['read']}"
                print(f"[{variant['name']:32}] {case['name']:20} 1re phrase {r['first_ms']} ms, total {r['total_ms']} ms,"
                      f" {r['tokens_in']}+{r['tokens_out']} tokens {r['error'] or ''}\n    {flags}\n    « {r['spoken']} »"
                      f"\n    écran : « {r['display']} »" + (f"\n    brut (avant filet) : « {r['raw']} »" if r["raw"] else ""))
                # Rester sous le quota par minute (les tokens de la réponse comptent aussi).
                time.sleep((r["tokens_in"] + r["tokens_out"]) / TOKENS_PER_MIN * 60 if not r["error"] else 30)

    print("\n| Variante | 1re phrase (médiane) | Total (médiane) | Tokens entrée/sortie | Mots marocains | Arabizi |"
          " > 2 phrases | Heures justes | Texte lu | Erreurs |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for name, rs in results.items():
        ok = [r for r in rs if not r["error"]]
        med = lambda key: round(statistics.median([r[key] for r in ok if r[key] is not None])) if ok else "-"  # noqa: E731
        clocks = [r["clock_ok"] for r in ok if r["clock_ok"] is not None]
        reads = [r["read"] for r in ok if r["read"]]
        read_hits = sum(int(x.split("/")[0]) for x in reads)
        read_total = sum(int(x.split("/")[1]) for x in reads)
        print(f"| {name} | {med('first_ms')} ms | {med('total_ms')} ms | {med('tokens_in')}/{med('tokens_out')} | "
              f"{sum(len(r['ma']) for r in ok)} | {sum(r['latin'] for r in ok)} | {sum(r['sentences'] > 2 for r in ok)} | "
              f"{sum(clocks)}/{len(clocks)} | {read_hits}/{read_total} | {len(rs) - len(ok)} |")


if __name__ == "__main__":
    main()
