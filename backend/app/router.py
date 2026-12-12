"""Routeur d'intentions par mots-clés : sans LLM, moins d'une milliseconde.

Reconnaît les commandes fréquentes en derja (lettres arabes ou arabizi), en arabe et en français :
- "repeat"   : « عاود », « 3awed », « répète »… (la phrase ne contient QUE cette commande)
  -> la dernière réponse est relue, sans appel au modèle ;
- "money"    : billets, dinars, flous… -> prompt spécialisé dinars ;
- "read"     : lis, اقرا, a9ra, qu'est-ce qui est écrit… -> prompt de lecture ;
- "describe" : décris, وصفلي, wasfli, où suis-je… -> prompt de description du lieu.
Tout le reste (None) passe par le prompt général. Ce sont des verbes de commande, jamais des lieux
ni des objets particuliers.
"""
import re
import unicodedata

Route = str  # "repeat" | "money" | "read" | "describe"


def normalize(text: str) -> str:
    """Minuscules, sans voyelles courtes, chadda, hamza ni accents ; ponctuation -> espaces."""
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")  # accents, harakat, chadda, hamza
    text = text.replace("ـ", "").translate(str.maketrans("ةى", "هي"))  # tatwil, ta marbouta, alif maqsoura
    return " ".join(re.sub(r"[^\w]", " ", text).split())


# Politesse et mots de remplissage : ignorés pour décider si la phrase n'est QU'une demande de répétition.
_FILLER = {"من", "فضلك", "عافاك", "يعيشك", "برك", "مره", "اخري", "اخرى", "s", "il", "te", "vous", "plait", "plaît",
           "please", "encore", "une", "fois", "stp", "svp", "ya", "basira", "بصيره", "مزال", "بالله"}
_REPEAT = re.compile(r"^(?:عاود\w*|اعاد\w*|اعد|اعيد\w*|كرر\w*|3aw+ed\w*|aw+ed|repete\w*|repeter|redis|redire|repeat|again)$")

_MONEY = re.compile(r"\b(?:ال)?(?:فلوس|دينار|دنانير|نقود|مليم)\w*|\b(?:flou?s+|floos|fluss|dinars?|argent|billets?|"
                    r"monnaie|money)\b")
_READ = re.compile(r"\b[اتن]?قرا\w*|\b(?:ال)?مكتوب\w*|\b(?:a|e|t|n)?(?:9|k)ra\w*|\b9rali\b|\bmektoub\b|\bmaktoub\b|"
                   r"\blis\b|\blire\b|\blisez\b|\bliseuse\b|\becrit\w*|\bread\b")
_DESCRIBE = re.compile(r"\b[اتن]?وصف\w*|\bصفلي\b|\b(?:ال)?بلاص\w*|\bوين انا\b|\b(?:wa?s+e?f|wsef|wesf|ousef)\w*|"
                       r"\bblasa\b|\bwin ana\b|\bdecri\w*|\bdescri\w*|\bou suis je\b|\bou je suis\b|\bou sommes nous\b")


def route(text: str | None) -> Route | None:
    """Intention reconnue dans la question (déjà transcrite), ou None pour le prompt général."""
    if not text:
        return None
    norm = normalize(text)
    words = [w for w in norm.split() if w not in _FILLER]
    if words and all(_REPEAT.match(w) for w in words):
        return "repeat"
    if _MONEY.search(norm):
        return "money"
    if _READ.search(norm):
        return "read"
    if _DESCRIBE.search(norm):
        return "describe"
    return None
