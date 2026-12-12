"""Frame Agent minimal : l'image est-elle exploitable ? (OpenCV uniquement, < 50 ms)

Vérifie le flou (variance du Laplacien, par tuiles) et la luminosité. Si l'image est
mauvaise, renvoie une consigne de cadrage et on n'appelle pas le modèle.
Seuils de départ, à calibrer avec de vraies photos du téléphone.
"""
from dataclasses import dataclass

import cv2
import numpy as np

ANALYSIS_WIDTH = 640     # on analyse une version réduite : rapide et seuils stables
BLUR_THRESHOLD = 100.0   # netteté (90e centile des tuiles) en dessous = flou
DARK_THRESHOLD = 40      # luminosité moyenne (0-255) en dessous = trop sombre
BRIGHT_THRESHOLD = 225   # au-dessus = surexposé

# (spoken_response, display_text) par problème et par langue
_HINTS = {
    "blurry": {
        "derja": ("ما تتحرّكش، نعاود نصوّر.", "Ma t7arrekch, n3awed nsawwer."),
        "fr": ("Ne bouge pas, je reprends.",) * 2,
        "ar": ("لا تتحرك، سأعيد التصوير.", None),
    },
    "dark": {
        "derja": ("الضو ضعيف برشا، قرّب لبلاصة فيها ضو.", "Edhaw dh3if barcha, 9arreb l blasa fiha dhaw."),
        "fr": ("C'est trop sombre, approche-toi d'une lumière.",) * 2,
        "ar": ("الإضاءة ضعيفة، اقترب من مصدر ضوء.", None),
    },
    "bright": {
        "derja": ("فما برشا ضو، بدّل الزاوية شوية.", "Fama barcha dhaw, baddel ezzawya chwaya."),
        "fr": ("Trop de lumière, change un peu d'angle.",) * 2,
        "ar": ("الضوء قوي جدا، غيّر الزاوية قليلا.", None),
    },
}


@dataclass
class FrameCheck:
    ok: bool
    problem: str | None = None       # blurry, dark, bright
    blur_score: float = 0.0
    brightness: float = 0.0


def decode_image(data: bytes) -> np.ndarray | None:
    """JPEG/PNG -> image BGR OpenCV (None si illisible)."""
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def _sharpness(gray: np.ndarray, grid: int = 4) -> float:
    """Variance du Laplacien sur une grille 4x4, 90e centile des tuiles.

    Une image nette a toujours au moins quelques zones nettes ; un grand ciel
    ou un mur uni ne la font donc pas passer pour floue (contrairement à la
    variance globale).
    """
    lap = cv2.Laplacian(gray, cv2.CV_64F)
    h, w = lap.shape
    tiles = [lap[i * h // grid:(i + 1) * h // grid, j * w // grid:(j + 1) * w // grid].var()
             for i in range(grid) for j in range(grid)]
    return float(np.percentile(tiles, 90))


def check_frame(img: np.ndarray) -> FrameCheck:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape
    if w > ANALYSIS_WIDTH:
        gray = cv2.resize(gray, (ANALYSIS_WIDTH, round(h * ANALYSIS_WIDTH / w)), interpolation=cv2.INTER_AREA)

    brightness = float(gray.mean())
    blur_score = _sharpness(gray)

    # La luminosité d'abord : une image sombre paraît aussi floue.
    if brightness < DARK_THRESHOLD:
        problem = "dark"
    elif brightness > BRIGHT_THRESHOLD:
        problem = "bright"
    elif blur_score < BLUR_THRESHOLD:
        problem = "blurry"
    else:
        problem = None
    return FrameCheck(ok=problem is None, problem=problem, blur_score=blur_score, brightness=brightness)


def frame_hint(problem: str, language: str) -> tuple[str, str | None]:
    """Consigne de cadrage : (texte à lire, texte à afficher)."""
    return _HINTS[problem][language]


def make_mosaic(images: list[np.ndarray], tile_width: int = 512) -> np.ndarray:
    """Assemble jusqu'à 4 vues en une grille 2×2 : une seule image envoyée au VLM (quota gratuit)."""
    h, w = images[0].shape[:2]
    tile_h = round(tile_width * h / w)
    tiles = [cv2.resize(img, (tile_width, tile_h), interpolation=cv2.INTER_AREA) for img in images[:4]]
    while len(tiles) < 4:
        tiles.append(np.zeros_like(tiles[0]))
    return np.vstack([np.hstack(tiles[0:2]), np.hstack(tiles[2:4])])


def resize_for_vlm(img: np.ndarray, max_side: int = 1024) -> bytes:
    """Réduit l'image (côté le plus long = 1024 px) et la réencode en JPEG 70 % pour le VLM."""
    h, w = img.shape[:2]
    scale = max_side / max(h, w)
    if scale < 1:
        img = cv2.resize(img, (round(w * scale), round(h * scale)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
    if not ok:
        raise ValueError("Encodage JPEG impossible")
    return buf.tobytes()
