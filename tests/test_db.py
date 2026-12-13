"""Base SQLite (backend/app/db.py), hors ligne, sur une base temporaire.

Usage : backend/.venv/Scripts/python tests/test_db.py
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.environ["BASIRA_DB"] = str(Path(tempfile.mkdtemp()) / "test.db")  # jamais la vraie base
sys.path.insert(0, str(ROOT / "backend"))
from app import db  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ok = 0
failed = 0


def check(name: str, condition: bool):
    global ok, failed
    print(("OK    " if condition else "ÉCHEC ") + name)
    ok, failed = ok + condition, failed + (not condition)


uid, token = db.create_user("أمين", "derja", "normal")
check("jeton long et aléatoire", len(token) >= 40)
with db.connect() as conn:
    stored = conn.execute("SELECT token_hash FROM users WHERE id = ?", (uid,)).fetchone()[0]
check("le jeton n'est jamais stocké en clair", stored != token and len(stored) == 64)

user = db.user_from_authorization(f"Bearer {token}")
check("bon jeton -> compte", user is not None and user["id"] == uid)
check("mauvais jeton -> None", db.user_from_authorization("Bearer faux") is None)
check("sans en-tête -> None", db.user_from_authorization(None) is None)
check("en-tête sans Bearer -> None", db.user_from_authorization(token) is None)

check("pas encore de lieu -> pas de phrase d'accueil", db.profile(user)["welcome"] is None)

db.save_place(uid, "قاعة درس", "قدّامك طاولات وكراسي.", "derja")
db.save_place(uid, "قاعة درس", None, "derja")  # même lieu dans les 30 min : mis à jour, pas ajouté
p = db.profile(user)
check("même lieu redemandé -> une seule ligne", len(p["recent_places"]) == 1)
check("la description est gardée", p["last_place"]["summary"] == "قدّامك طاولات وكراسي.")
check("accueil derja", p["welcome"] == "عسلامة أمين، أنا بصيرة. آخر مرة كنت في قاعة درس، اليوم.")

for i in range(7):
    db.save_place(uid, f"lieu {i}", None, "derja")
p = db.profile(user)
check("5 derniers lieux seulement", len(p["recent_places"]) == 5)
check("le plus récent en premier", p["last_place"]["place_type"] == "lieu 6")

# Dates : hier / il y a 3 jours
yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
check("hier en derja", db.welcome_text("أمين", {"place_type": "مقهى", "language": "derja",
                                                "created_at": yesterday}, "derja").endswith("البارح."))
three = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat()
check("il y a 3 jours en français", db.welcome_text("Amine", {"place_type": "un café", "language": "fr",
                                                              "created_at": three}, "fr")
      == "Bonjour Amine, je suis Basira. La dernière fois, tu étais ici : un café, il y a 3 jours.")
check("prénom latin non lu par la voix arabe",
      db.welcome_text("Amine", {"place_type": "مقهى", "language": "derja", "created_at": yesterday}, "derja")
      == "عسلامة، أنا بصيرة. آخر مرة كنت في مقهى، البارح.")
check("lieu noté dans une autre langue -> pas lu",
      db.welcome_text("Amine", {"place_type": "un café", "language": "fr", "created_at": yesterday}, "derja") is None)

db.update_prefs(uid, "fr", "slow")
p = db.profile(db.user_from_authorization(f"Bearer {token}"))
check("préférences mises à jour", p["preferred_language"] == "fr" and p["voice_speed"] == "slow")
check("objets personnels : table prête, vide", p["personal_objects"] == [])

uid2, token2 = db.create_user("Sarra", "fr", "normal")
db.save_place(uid2, "une pharmacie", None, "fr")
check("chaque compte ne voit que ses lieux", all(pl["place_type"] != "une pharmacie"
                                                 for pl in db.profile(user)["recent_places"]))

db.delete_user(uid)
check("compte supprimé -> jeton refusé", db.user_from_authorization(f"Bearer {token}") is None)
with db.connect() as conn:
    left = conn.execute("SELECT COUNT(*) FROM places WHERE user_id = ?", (uid,)).fetchone()[0]
check("ses lieux sont supprimés aussi", left == 0)
check("l'autre compte reste", db.user_from_authorization(f"Bearer {token2}") is not None)

print(f"\n{ok}/{ok + failed} vérifications réussies")
sys.exit(1 if failed else 0)
