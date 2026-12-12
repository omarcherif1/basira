"""Guidage en temps réel : une image par seconde -> détecteur local (YOLO) -> phrase courte.

Aucun appel au VLM ici (quota gratuit) : la cible (« door », « sink »…) a été choisie
une fois par le VLM dans /api/assistant/ask, à partir de la demande de la personne.
"""
from app.schemas import DetectedObject, GuideTickResponse
from app.spatial import feedback_for

# Obstacles surveillés pendant le guidage (classes génériques, valables partout).
OBSTACLES = {
    "person": {"derja": "شخص", "ar": "شخص", "fr": "une personne"},
    "chair": {"derja": "كرسي", "ar": "كرسي", "fr": "une chaise"},
    "table": {"derja": "طاولة", "ar": "طاولة", "fr": "une table"},
    "bench": {"derja": "بنك", "ar": "مقعد", "fr": "un banc"},
    "trash can": {"derja": "بوبالة", "ar": "سلة مهملات", "fr": "une poubelle"},
    "box": {"derja": "كرطونة", "ar": "صندوق", "fr": "un carton"},
    "stairs": {"derja": "دروج", "ar": "درج", "fr": "des escaliers"},
}

_SIDE = {"derja": ("يسارك", "يمينك"), "ar": ("اليسار", "اليمين"), "fr": ("gauche", "droite")}

_PHRASES = {
    "derja": {
        "searching": "دور بشوية بشوية.",
        "turn": "{name} على ساعة {hour}، دور شوية على {side}.",
        "ahead_far": "{name} قدّامك، امشي.",
        "ahead_near": "{name} قدّامك قريب، امشي بشوية.",
        "arrived": "وصلت، {name} قدّامك قريب برشا.",
        "obstacle": "ردّ بالك، {obstacle} قدّامك.",
    },
    "ar": {
        "searching": "استدر ببطء.",
        "turn": "{name} على الساعة {hour}، استدر قليلا إلى {side}.",
        "ahead_far": "{name} أمامك، تقدّم.",
        "ahead_near": "{name} أمامك قريب، تقدّم ببطء.",
        "arrived": "وصلت، {name} أمامك مباشرة.",
        "obstacle": "انتبه، {obstacle} أمامك.",
    },
    "fr": {
        "searching": "Tourne lentement.",
        "turn": "{name} à {hour} heures, tourne un peu à {side}.",
        "ahead_far": "{name} devant toi, avance.",
        "ahead_near": "{name} devant toi, tout proche, avance doucement.",
        "arrived": "Tu y es, {name} est juste devant toi.",
        "obstacle": "Attention, {obstacle} devant toi.",
    },
}


def clock_from_x(x: float) -> int:
    """Centre horizontal de la boîte (0 = bord gauche, 1 = bord droit) -> heure d'horloge.

    Le champ de la caméra d'un téléphone fait ~65° : on ne voit que de 10 h à 2 h.
    """
    if x < 0.12:
        return 10
    if x < 0.35:
        return 11
    if x <= 0.65:
        return 12
    if x <= 0.88:
        return 1
    return 2


def proximity_from_size(size: float) -> str:
    """Plus grande dimension relative de la boîte (0 à 1) -> proximité (jamais de mètres)."""
    if size >= 0.7:
        return "very_near"
    if size >= 0.35:
        return "near"
    return "far"


def to_object(det: dict) -> DetectedObject:
    return DetectedObject(
        label=det["label"],
        clock_position=clock_from_x(det["x"]),
        proximity=proximity_from_size(det["size"]),
        confidence=round(det["confidence"], 2),
    )


def guide_step(detections: list[dict], target: str, name: str, language: str) -> GuideTickResponse:
    """Décide quoi dire pour cette image. `detections` vient de detector.detect()."""
    phrases = _PHRASES[language]
    objects = [to_object(d) for d in detections]
    targets = sorted((o for o in objects if o.label == target), key=lambda o: -o.confidence)
    goal = targets[0] if targets else None

    # 1. Sécurité d'abord : obstacle très proche devant (sauf si c'est la cible elle-même).
    obstacles = [o for o in objects if o.label != target and o.label in OBSTACLES
                 and o.proximity == "very_near" and o.clock_position in (11, 12, 1)]
    if obstacles:
        obs = obstacles[0]
        return GuideTickResponse(
            event="obstacle", interrupt=True, target=goal, obstacle=obs,
            spoken=phrases["obstacle"].format(obstacle=OBSTACLES[obs.label][language]),
            feedback=feedback_for(obs.clock_position, obs.proximity),
        )

    # 2. Cible pas encore vue : continuer à tourner.
    if goal is None:
        return GuideTickResponse(event="searching", spoken=phrases["searching"])

    feedback = feedback_for(goal.clock_position, goal.proximity)
    if goal.clock_position != 12:
        side = _SIDE[language][0 if goal.clock_position in (9, 10, 11) else 1]
        spoken = phrases["turn"].format(name=name, hour=goal.clock_position, side=side)
        return GuideTickResponse(event="turn", spoken=spoken, target=goal, feedback=feedback)
    if goal.proximity == "very_near":
        return GuideTickResponse(event="arrived", spoken=phrases["arrived"].format(name=name),
                                 target=goal, feedback=feedback)
    key = "ahead_near" if goal.proximity == "near" else "ahead_far"
    return GuideTickResponse(event="ahead", spoken=phrases[key].format(name=name), target=goal, feedback=feedback)
