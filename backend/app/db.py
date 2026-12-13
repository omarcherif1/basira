"""Base SQLite : comptes, derniers lieux et objets personnels.

- Un compte = un jeton secret, créé à l'inscription et gardé chiffré dans le téléphone. Seule son
  empreinte SHA-256 est stockée ici : la base volée ne permet pas de se connecter.
- Derniers lieux : type de lieu (et description courte si la personne a demandé de décrire le lieu),
  pour l'accueillir à la prochaine utilisation. Les 5 derniers seulement.
- Objets personnels : table prête, la fonction elle-même est une perspective.

Jamais d'image, d'audio, de texte de question, ni de réponse marquée « information sensible ».
Fichier : backend/data/basira.db (ignoré par git), ou BASIRA_DB dans .env.
"""
import hashlib
import os
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

DB_PATH = Path(os.getenv("BASIRA_DB") or Path(__file__).resolve().parent.parent / "data" / "basira.db")
MAX_PLACES = 5
SAME_PLACE_MINUTES = 30  # même lieu redemandé dans ce délai : on met à jour au lieu d'ajouter
TUNIS = ZoneInfo("Africa/Tunis")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    preferred_language TEXT NOT NULL DEFAULT 'derja',
    voice_speed TEXT NOT NULL DEFAULT 'normal',
    token_hash TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    last_seen_at TEXT
);
CREATE TABLE IF NOT EXISTS places (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    place_type TEXT NOT NULL,
    summary TEXT,
    language TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS places_by_user ON places(user_id, id);
CREATE TABLE IF NOT EXISTS personal_objects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    base_label TEXT,
    description TEXT,
    last_place TEXT,
    last_seen_at TEXT,
    created_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def connect() -> sqlite3.Connection:
    """Une connexion par appel : simple et sans souci de threads (FastAPI répond dans plusieurs threads)."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def create_user(name: str, language: str, voice_speed: str) -> tuple[int, str]:
    """Nouveau compte -> (id, jeton). Le jeton n'est renvoyé qu'ici, une seule fois."""
    token = secrets.token_urlsafe(32)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (name, preferred_language, voice_speed, token_hash, created_at, last_seen_at) "
            "VALUES (?, ?, ?, ?, ?, ?)", (name, language, voice_speed, _hash(token), _now(), _now()))
        return cur.lastrowid, token


def user_from_authorization(header: str | None) -> dict | None:
    """En-tête « Authorization: Bearer <jeton> » -> le compte, ou None si absent ou inconnu."""
    if not header or not header.startswith("Bearer "):
        return None
    token = header.removeprefix("Bearer ").strip()
    if not token:
        return None
    with connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE token_hash = ?", (_hash(token),)).fetchone()
        if row is None:
            return None
        conn.execute("UPDATE users SET last_seen_at = ? WHERE id = ?", (_now(), row["id"]))
        return dict(row)


def update_prefs(user_id: int, language: str | None, voice_speed: str | None) -> None:
    with connect() as conn:
        if language:
            conn.execute("UPDATE users SET preferred_language = ? WHERE id = ?", (language, user_id))
        if voice_speed:
            conn.execute("UPDATE users SET voice_speed = ? WHERE id = ?", (voice_speed, user_id))


def delete_user(user_id: int) -> None:
    """Supprime le compte et tout ce qui lui est lié (lieux, objets)."""
    with connect() as conn:
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))


def save_place(user_id: int, place_type: str, summary: str | None, language: str) -> None:
    """Mémorise le lieu de la dernière utilisation (5 derniers lieux gardés)."""
    place_type = place_type.strip()[:60]
    if not place_type:
        return
    summary = summary.strip()[:300] if summary else None
    with connect() as conn:
        last = conn.execute("SELECT * FROM places WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)).fetchone()
        recent = last and (datetime.now(timezone.utc) - datetime.fromisoformat(last["created_at"])).total_seconds() \
            < SAME_PLACE_MINUTES * 60
        if recent and last["place_type"] == place_type:
            conn.execute("UPDATE places SET created_at = ?, summary = COALESCE(?, summary) WHERE id = ?",
                         (_now(), summary, last["id"]))
        else:
            conn.execute("INSERT INTO places (user_id, place_type, summary, language, created_at) "
                         "VALUES (?, ?, ?, ?, ?)", (user_id, place_type, summary, language, _now()))
        conn.execute("DELETE FROM places WHERE user_id = ? AND id NOT IN "
                     "(SELECT id FROM places WHERE user_id = ? ORDER BY id DESC LIMIT ?)",
                     (user_id, user_id, MAX_PLACES))


def profile(user: dict) -> dict:
    """Ce que l'appli reçoit à l'ouverture : préférences, derniers lieux, objets, phrase d'accueil."""
    with connect() as conn:
        places = [dict(r) for r in conn.execute(
            "SELECT place_type, summary, language, created_at FROM places WHERE user_id = ? ORDER BY id DESC",
            (user["id"],))]
        objects = [dict(r) for r in conn.execute(
            "SELECT name, base_label, description, last_place, last_seen_at FROM personal_objects "
            "WHERE user_id = ? ORDER BY id", (user["id"],))]
    language = user["preferred_language"]
    return {
        "user_id": user["id"],
        "name": user["name"],
        "preferred_language": language,
        "voice_speed": user["voice_speed"],
        "created_at": user["created_at"],
        "last_place": places[0] if places else None,
        "recent_places": places,
        "personal_objects": objects,
        "welcome": welcome_text(user["name"], places[0] if places else None, language),
    }


def _days_ago(iso: str) -> int:
    then = datetime.fromisoformat(iso).astimezone(TUNIS).date()
    return (datetime.now(TUNIS).date() - then).days


_WHEN = {
    "derja": lambda d: "اليوم" if d == 0 else "البارح" if d == 1 else f"من {d} أيّام",
    "ar": lambda d: "اليوم" if d == 0 else "أمس" if d == 1 else f"منذ {d} أيام",
    "fr": lambda d: "aujourd'hui" if d == 0 else "hier" if d == 1 else f"il y a {d} jours",
}


def welcome_text(name: str, last_place: dict | None, language: str) -> str | None:
    """« عسلامة أمين، أنا بصيرة. آخر مرة كنت في قاعة درس، البارح. » ; None s'il n'y a encore aucun lieu.
    Même début que l'accueil du premier lancement ; l'appli enchaîne avec la consigne pour parler.
    Le lieu est dit seulement s'il a été noté dans la même langue (sinon la voix le lirait mal)."""
    if not last_place or last_place["language"] != language:
        return None
    when = _WHEN.get(language, _WHEN["derja"])(_days_ago(last_place["created_at"]))
    place = last_place["place_type"]
    if language == "fr":
        return f"Bonjour {name}, je suis Basira. La dernière fois, tu étais ici : {place}, {when}."
    # Voix arabe : un prénom en lettres latines serait mal lu, on le laisse de côté.
    who = f" {name}" if name and not any("a" <= c.lower() <= "z" for c in name) else ""
    hello = "عسلامة" if language == "derja" else "مرحبا"
    return f"{hello}{who}، أنا بصيرة. آخر مرة كنت في {place}، {when}."
