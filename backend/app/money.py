"""Money Agent : billets en dinars reconnus en local par un YOLO entraîné (ml/billets/), sans appel Groq.

- Modèle chargé UNE fois au démarrage (load(), appelé par main.py) : best.onnx si onnxruntime est
  installé, sinon best.pt ; préchauffé sur une image vide. Exécuté sur le processeur (la carte
  graphique sert à YOLOE).
- Détection à conf 0,25, puis NMS sans tenir compte de la classe (IoU 0,5) : un billet n'est jamais
  compté deux fois, même si le modèle hésite entre deux valeurs.
- Billet « sûr » : confiance >= 0,6 ET boîte qui ne touche pas le bord de l'image (sinon billet coupé)
  ET boîte d'au moins 15 % de l'image (sinon trop loin : on demande de rapprocher).
- Rien >= 0,4 : answer() rend None et la question passe au prompt dinars de Groq (secours).
"""
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from app.guide import to_object
from app.schemas import AskResponse, DetectedObject, Money

log = logging.getLogger("basira")

MODEL_DIR = Path(__file__).resolve().parents[2] / "ml" / "billets"
IMGSZ = 800  # taille d'entraînement du modèle (train_args.imgsz)
DETECT_CONF = 0.25
NMS_IOU = 0.5
SURE_CONF = 0.6
FOUND_CONF = 0.4  # en dessous, aucun billet trouvé : secours Groq
EDGE_MARGIN = 0.01  # boîte à moins de 1 % du bord : le billet est coupé
# Boîte plus petite que 15 % de l'image : billet trop loin pour être sûr (« قرّبها »). Ajouté après des faux
# billets à 0,6-0,67 sur de petits objets (bouchon de carafe, pastille d'affiche) dans tests/photos.
MIN_SURE_SIZE = 0.15

_model = None
_names: list[str] = []
_lock = threading.Lock()
# Toujours le même thread pour le modèle : sur un nouveau thread (une requête = un thread), le processeur
# recrée ses fils de calcul. Mesuré dans le serveur : 300 à 1 450 ms par photo, contre ~50 ms ainsi.
_cpu_thread = ThreadPoolExecutor(max_workers=1, thread_name_prefix="money")


def class_names() -> list[str]:
    """Noms des classes, dans l'ordre des indices du modèle (ml/billets/classes.txt : 10, 20, 5, 50)."""
    return [line.strip() for line in (MODEL_DIR / "classes.txt").read_text(encoding="utf-8").splitlines()
            if line.strip()]


def value_of(name: str) -> int:
    """Nom de classe -> valeur en dinars (« 20 » -> 20). ValueError si ce n'est pas un billet connu."""
    match = re.fullmatch(r"\s*(?:tnd[_ ]?)?(\d+)\s*(?:tnd|dt|dinars?)?\s*", name.lower())
    value = int(match.group(1)) if match else None
    if value not in (5, 10, 20, 50):
        raise ValueError(f"Classe de billet inconnue : {name!r}")
    return value


def load():
    """Charge et préchauffe le modèle (une seule fois). Sans les fichiers : Money Agent indisponible."""
    return _cpu_thread.submit(_load).result()


def _load():
    global _model, _names
    with _lock:
        if _model is not None:
            return _model
        from ultralytics import YOLO

        try:
            import onnxruntime  # noqa: F401
            path = MODEL_DIR / "best.onnx"
        except ImportError:
            path = MODEL_DIR / "best.pt"
        t = time.perf_counter()
        model = YOLO(str(path), task="detect")
        names = class_names()
        built_in = getattr(model, "names", None) or {}
        if built_in and [built_in[i] for i in sorted(built_in)] != names:
            raise RuntimeError(f"classes.txt {names} ne correspond pas au modèle {built_in}")
        for name in names:
            value_of(name)  # chaque classe doit être un billet connu
        model.predict(np.zeros((IMGSZ, IMGSZ, 3), dtype=np.uint8), imgsz=IMGSZ, device="cpu", verbose=False)
        _model, _names = model, names
        log.info("Money Agent : %s chargé et préchauffé en %.1f s (processeur)", path.name, time.perf_counter() - t)
        return _model


def _iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """IoU entre une boîte a (x1, y1, x2, y2) et chaque boîte de b."""
    x1, y1 = np.maximum(a[0], b[:, 0]), np.maximum(a[1], b[:, 1])
    x2, y2 = np.minimum(a[2], b[:, 2]), np.minimum(a[3], b[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda box: (box[..., 2] - box[..., 0]) * (box[..., 3] - box[..., 1])  # noqa: E731
    return inter / (area(a) + area(b) - inter + 1e-9)


def nms_any_class(boxes: np.ndarray, confs: np.ndarray, iou: float = NMS_IOU) -> list[int]:
    """Indices gardés : la boîte la plus sûre l'emporte, quelle que soit sa classe."""
    order = list(np.argsort(-confs))
    keep = []
    while order:
        best = order.pop(0)
        keep.append(best)
        if order:
            overlaps = _iou(boxes[best], boxes[order])
            order = [i for i, o in zip(order, overlaps) if o <= iou]
    return keep


def detect(img: np.ndarray, steps: dict[str, int] | None = None) -> list[dict]:
    """Billets de l'image : {value, confidence, sure, cut, x, size, label}, les plus sûrs d'abord."""
    return _cpu_thread.submit(_detect, img, steps).result()


def _detect(img: np.ndarray, steps: dict[str, int] | None) -> list[dict]:
    model = _load()
    t = time.perf_counter()
    result = model.predict(img, conf=DETECT_CONF, imgsz=IMGSZ, device="cpu", verbose=False)[0]
    if steps is not None:
        steps["money_model"] = round((time.perf_counter() - t) * 1000)
    return notes_from(result.boxes.xyxy.cpu().numpy(), result.boxes.conf.cpu().numpy(),
                      result.boxes.cls.cpu().numpy().astype(int), img.shape[1], img.shape[0])


def notes_from(boxes: np.ndarray, confs: np.ndarray, classes: np.ndarray, w: int, h: int,
               names: list[str] | None = None) -> list[dict]:
    """Sorties brutes du modèle -> billets dédoublonnés, chacun marqué sûr / coupé."""
    names = names or _names
    mx, my = EDGE_MARGIN * w, EDGE_MARGIN * h
    notes = []
    for i in nms_any_class(boxes, confs):
        x1, y1, x2, y2 = boxes[i]
        cut = x1 <= mx or y1 <= my or x2 >= w - mx or y2 >= h - my
        value = value_of(names[classes[i]])
        size = float(max((x2 - x1) / w, (y2 - y1) / h))
        notes.append({"value": value, "confidence": float(confs[i]), "cut": bool(cut),
                      "sure": bool(confs[i] >= SURE_CONF and not cut and size >= MIN_SURE_SIZE),
                      "label": f"banknote {value} TND", "x": float((x1 + x2) / 2 / w), "size": size})
    return notes


# --- Réponses (spoken en lettres arabes pour la derja ; display pour l'écran) ---

def _sentences(sure: list[int], unsure: int, language: str) -> tuple[str, str | None]:
    total = sum(sure)
    if language == "fr":
        parts = []
        if len(sure) == 1:
            parts.append(f"Tu as un billet de {total} dinars.")
        elif sure:
            parts.append(f"Tu as {total} dinars : " + " et ".join(f"un billet de {v}" for v in sure) + ".")
        if unsure:
            parts.append("Il y a un billet dont je ne suis pas sûr, rapproche-le ou retourne-le."
                         if unsure == 1 else f"Il y a {unsure} billets dont je ne suis pas sûr, rapproche-les ou retourne-les.")
        text = " ".join(parts)
        return text, text
    if language == "ar":
        parts = []
        if len(sure) == 1:
            parts.append(f"لديك ورقة {total} دينار.")
        elif sure:
            parts.append(f"لديك {total} دينار: " + " و ".join(f"ورقة {v}" for v in sure) + ".")
        if unsure:
            parts.append("هناك ورقة لست متأكدا منها، قرّبها أو اقلبها." if unsure == 1
                         else f"هناك {unsure} أوراق لست متأكدا منها، قرّبها أو اقلبها.")
        return " ".join(parts), None
    spoken, display = [], []
    if len(sure) == 1:
        spoken.append(f"عندك ورقة {total} دينار.")
        display.append(f"3andek wra9a {total} dinar.")
    elif sure:
        spoken.append(f"عندك {total} دينار : " + " و ".join(f"ورقة {v}" for v in sure) + ".")
        display.append(f"3andek {total} dinar : " + " w ".join(f"wra9a {v}" for v in sure) + ".")
    if unsure == 1:
        spoken.append("فمّا ورقة موش متأكد منها، قرّبها ولا اقلبها.")
        display.append("Famma wra9a mouch met2akked menha, 9arrebha walla a9lebha.")
    elif unsure:
        spoken.append(f"فمّا {unsure} ورقات موش متأكد منهم، قرّبهم ولا اقلبهم.")
        display.append(f"Famma {unsure} wra9at mouch met2akked menhom, 9arrebhom walla a9lebhom.")
    return " ".join(spoken), " ".join(display)


_NOTHING = {
    "derja": ("ما نشوفش فلوس، قرّب الورقة للكاميرا.", "Ma nchoufech flous, 9arreb el wra9a lel camera."),
    "fr": ("Je ne vois pas d'argent, rapproche le billet de la caméra.",) * 2,
    "ar": ("لا أرى نقودا، قرّب الورقة من الكاميرا.", None),
}


_FRENCH = re.compile(r"\b(?:combien|argent|billets?|monnaie|j'ai|est-ce|quel|quelle|compte)\b", re.I)


def answer_language(transcript: str | None, preferred: str) -> str:
    """Langue de la réponse sans modèle : celle de la question (on répond dans la langue de la question)."""
    if not transcript:
        return preferred
    if re.search(r"[\u0600-\u06FF]", transcript):  # lettres arabes : derja, sauf si l'arabe est préféré
        return "ar" if preferred == "ar" else "derja"
    return "fr" if _FRENCH.search(transcript) else "derja"  # sinon arabizi (« chhal 3andi flous »)


def nothing_seen(transcript: str | None, language: str, camera_source: str, steps: dict[str, int]) -> AskResponse:
    """« ما نشوفش فلوس » : rien vu en local, et le secours Groq n'a pas pu répondre."""
    language = answer_language(transcript, language)
    spoken, display = _NOTHING[language]
    return AskResponse(intent="money", language=language, camera_source=camera_source, transcript=transcript,
                       spoken_response=spoken, display_text=display, money=Money(), latency_steps=steps)


def answer(img: np.ndarray, transcript: str | None, language: str, camera_source: str,
           steps: dict[str, int]) -> AskResponse | None:
    """Réponse locale aux questions d'argent, ou None si aucun billet >= 0,4 (-> prompt dinars Groq)."""
    t = time.perf_counter()
    notes = detect(img, steps)
    steps["money"] = round((time.perf_counter() - t) * 1000)
    if not any(n["confidence"] >= FOUND_CONF for n in notes):
        return None
    language = answer_language(transcript, language)
    sure = sorted((n["value"] for n in notes if n["sure"]), reverse=True)
    # Pas sûr : billet coupé, trop petit, ou confiance entre 0,4 et 0,6 (sous 0,4 : sans doute pas un billet).
    unsure = sum(not n["sure"] and (n["cut"] or n["confidence"] >= FOUND_CONF) for n in notes)
    spoken, display = _sentences(sure, unsure, language)
    objects: list[DetectedObject] = [to_object(n) for n in notes[:3]]
    return AskResponse(intent="money", language=language, camera_source=camera_source, transcript=transcript,
                       spoken_response=spoken, display_text=display, objects=objects,
                       money=Money(notes=sure, total=sum(sure), unsure=unsure), latency_steps=steps,
                       uncertainty="billet pas sûr (plié, coupé ou retourné)" if unsure else None)
