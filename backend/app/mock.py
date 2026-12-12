"""MODE MAQUETTE : réponses factices réalistes, sans appel aux modèles.

Sert UNIQUEMENT à ce que le mobile avance sans attendre l'IA. Les mots-clés
et scénarios ci-dessous ne doivent jamais être réutilisés dans la vraie
logique, qui reste générique (aucun lieu, objet ou scénario codé en dur).
"""
import re

from app.schemas import AskResponse, DetectedObject, Hazard
from app.spatial import feedback_for

# Écrire « #flou » dans la question force une image refusée (test du chemin cadrage).
FORCE_BLUR_TAG = "#flou"

_KEYWORDS = [  # l'ordre compte : le premier qui correspond gagne
    ("hazard", r"9odd?emi|devant moi|قدامي|danger|obstacle|rod balek"),
    ("place", r"wasfli el blasa|endroit|\blieu\b|win ena|où suis|وصفلي البلاصة|المكان|وين انا"),
    ("money", r"flous|dinar|argent|billet|فلوس|دينار"),
    ("read_text", r"a9ra|\blis\b|lire|مكتوب|اقرا|اقرأ|ktiba"),
    ("find_object", r"\bwin\b|où est|où sont|وين|ndawer"),
    ("describe", r"wasf|décri|decri|وصف|chnowa|chnoua|شنوة"),
]

_FAKE_TRANSCRIPT = {
    "derja": "وصفلي شنوة فما",
    "fr": "décris-moi ce qu'il y a",
    "ar": "صف لي ما يوجد",
}

# Chaque texte = (spoken_response, display_text).
# derja : lettres arabes pour la voix, arabizi pour l'écran ; fr : identique ; ar : pas de display_text.
_FRAME_HINT = {
    "derja": ("ما تتحرّكش، نعاود نصوّر.", "Ma t7arrekch, n3awed nsawwer."),
    "fr": ("Ne bouge pas, je reprends.", "Ne bouge pas, je reprends."),
    "ar": ("لا تتحرك، سأعيد التصوير.", None),
}

# intent -> (textes par langue, objets, danger, incertitude)
_SCENARIOS = {
    "describe": (
        {
            "derja": ("فما طاولة على ساعة 12، قريبة. فما كرسي فارغ على ساعة 2، قريب.",
                      "Fama tawla 3la sa3a 12, 9riba. Fama korsi fergha 3la sa3a 2, 9rib."),
            "fr": ("Une table à 12 heures, proche. Une chaise libre à 2 heures, proche.",) * 2,
            "ar": ("توجد طاولة على الساعة 12، قريبة. وكرسي فارغ على الساعة 2، قريب.", None),
        },
        [("table", None, 12, "near", 0.91), ("chair", None, 2, "near", 0.88)],
        None,
        None,
    ),
    "read_text": (
        {
            "derja": ("مكتوب « Toilettes Hommes / رجال ». فما كتيبة صغيرة تحتها ما نجّمتش نقراها مليح.",
                      "Mektoub « Toilettes Hommes / رجال ». Fama ktiba sghira ta7tha ma najjamtech na9raha mli7."),
            "fr": ("C'est écrit « Toilettes Hommes / رجال ». Il y a un petit texte en dessous que je n'arrive pas à lire.",) * 2,
            "ar": ("مكتوب « Toilettes Hommes / رجال ». يوجد نص صغير تحته لم أتمكن من قراءته جيدا.", None),
        },
        [("sign", None, 12, "near", 0.95)],
        None,
        "petit texte illisible sous le panneau",
    ),
    "money": (
        {
            "derja": ("عندك 30 دينار: 20 و10.", "3andek 30 dinar: 20 w 10."),
            "fr": ("Tu as 30 dinars : un billet de 20 et un de 10.",) * 2,
            "ar": ("عندك 30 دينارا: ورقة 20 وورقة 10.", None),
        },
        [("banknote_20_tnd", None, 12, "very_near", 0.97), ("banknote_10_tnd", None, 12, "very_near", 0.93)],
        None,
        None,
    ),
    "find_object": (
        {
            "derja": ("ساكشي على ساعة 2، بعيد شوية.", "Sakchi 3la sa3a 2, b3id chwaya."),
            "fr": ("Ton sac est à 2 heures, un peu loin.",) * 2,
            "ar": ("حقيبتك على الساعة 2، بعيدة قليلا.", None),
        },
        [("backpack", "sakchi", 2, "far", 0.86)],
        None,
        None,
    ),
    "place": (
        {
            "derja": ("إنتي في قاعة طويلة، الباب على ساعة 9. فما كرسي فارغ على ساعة 2، قريب.",
                      "Enti f 9a3a twila, el beb 3la sa3a 9. Fama korsi fergha 3la sa3a 2, 9rib."),
            "fr": ("Tu es dans une salle rectangulaire, la porte est à 9 heures. Une chaise libre à 2 heures, proche.",) * 2,
            "ar": ("أنت في قاعة مستطيلة، الباب على الساعة 9. كرسي فارغ على الساعة 2، قريب.", None),
        },
        [("chair", None, 2, "near", 0.88), ("door", None, 9, "far", 0.90)],
        None,
        None,
    ),
    "hazard": (
        {
            "derja": ("ردّ بالك! حاجة في القاعة على ساعة 12، قريبة برشا.",
                      "Rod balek! 7aja fel 9a3a 3la sa3a 12, 9riba barcha."),
            "fr": ("Attention ! Un objet par terre à 12 heures, très proche.",) * 2,
            "ar": ("انتبه! شيء على الأرض على الساعة 12، قريب جدا.", None),
        },
        [("bag", None, 12, "very_near", 0.90)],
        ("bag", 12, "very_near", 0.90),
        None,
    ),
    "question": (
        {
            "derja": ("فما كرسي فارغ على ساعة 2، قريب، أما موش متأكّد.",
                      "Fama korsi fergha 3la sa3a 2, 9rib, ama mech mitakked."),
            "fr": ("Il y a une chaise libre à 2 heures, proche, mais je ne suis pas sûr.",) * 2,
            "ar": ("يوجد كرسي فارغ على الساعة 2، قريب، لكنني لست متأكدا.", None),
        },
        [("chair", None, 2, "near", 0.62)],
        None,
        "confiance faible (0.62)",
    ),
}


def guess_intent(text: str | None) -> str:
    if not text:
        return "describe"
    low = text.lower()
    for intent, pattern in _KEYWORDS:
        if re.search(pattern, low):
            return intent
    return "question"


def mock_ask(question: str | None, has_audio: bool, language: str, camera_source: str) -> AskResponse:
    transcript = question or (_FAKE_TRANSCRIPT[language] if has_audio else None)
    intent = guess_intent(transcript)

    if transcript and FORCE_BLUR_TAG in transcript:
        spoken, display = _FRAME_HINT[language]
        return AskResponse(
            intent=intent, language=language, camera_source=camera_source, transcript=transcript,
            frame_ok=False, frame_hint=spoken, spoken_response=spoken, display_text=display,
        )

    texts, objects, hazard, uncertainty = _SCENARIOS[intent]
    spoken, display = texts[language]
    objs = [
        DetectedObject(label=l, personal_name=n, clock_position=c, proximity=p, confidence=conf)
        for l, n, c, p, conf in objects
    ]
    main = objs[0]
    return AskResponse(
        intent=intent,
        language=language,
        camera_source=camera_source,
        transcript=transcript,
        objects=objs,
        feedback=feedback_for(main.clock_position, main.proximity),
        hazard=Hazard(label=hazard[0], clock_position=hazard[1], proximity=hazard[2], confidence=hazard[3]) if hazard else None,
        uncertainty=uncertainty,
        spoken_response=spoken,
        display_text=display,
    )
