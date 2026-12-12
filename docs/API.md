# API Basira — v0.1 (mode maquette)

Contrat entre le mobile et le backend. Les schémas de référence sont dans [backend/app/schemas.py](../backend/app/schemas.py) : toute modification doit être reportée ici.

## Lancer le backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows   (macOS/Linux : source .venv/bin/activate)
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- **Sans `VLM_API_KEY` dans `backend/.env`, le backend tourne en MODE MAQUETTE** : réponses factices réalistes, sans appel à l'IA. C'est le mode à utiliser pour développer le mobile.
- Documentation interactive (pour essayer les endpoints dans le navigateur) : `http://<IP-du-PC>:8000/docs`.
- **Depuis le téléphone :** le téléphone et le PC doivent être sur le même Wi-Fi. Utiliser l'IP locale du PC (`ipconfig` sur Windows), par exemple `http://192.168.1.6:8000`, jamais `localhost`. Sur Windows, autoriser Python dans le pare-feu (réseau privé) si le téléphone n'arrive pas à se connecter.

## Endpoints

| Méthode | Endpoint | État |
|---|---|---|
| GET | `/api/health` | ✅ |
| POST | `/api/assistant/ask` | ✅ maquette |
| POST | `/api/context/tick` | 🟡 squelette (P1), renvoie toujours `event: "none"` |

### GET /api/health

```bash
curl http://localhost:8000/api/health
```
```json
{"status": "ok", "version": "0.1.0", "mock_mode": true}
```

### POST /api/assistant/ask

Point d'entrée principal : une photo + une question (vocale ou texte). Requête en **multipart/form-data**.

| Champ | Type | Obligatoire | Valeurs |
|---|---|---|---|
| `image` | fichier | oui | JPEG ou PNG, 10 Mo max |
| `audio` | fichier | non | question vocale (m4a, wav…) |
| `question` | texte | non | question écrite, si pas d'audio |
| `language` | texte | non | `derja` (défaut), `ar`, `fr` |
| `camera_source` | texte | non | `phone` (défaut), `glasses` |

Sans audio ni question, le backend fait une description de la scène.

```bash
curl http://localhost:8000/api/assistant/ask \
  -F "image=@photo.jpg" \
  -F "question=chhal 3andi flous ?" \
  -F "language=derja"
```
```json
{
  "success": true,
  "intent": "money",
  "language": "derja",
  "camera_source": "phone",
  "frame_ok": true,
  "frame_hint": null,
  "transcript": "chhal 3andi flous ?",
  "objects": [
    {"label": "banknote_20_tnd", "personal_name": null, "clock_position": 12, "proximity": "very_near", "confidence": 0.97},
    {"label": "banknote_10_tnd", "personal_name": null, "clock_position": 12, "proximity": "very_near", "confidence": 0.93}
  ],
  "feedback": {"audio_pan": 0.0, "haptic_intensity": 1.0},
  "hazard": null,
  "privacy_mode": false,
  "uncertainty": null,
  "spoken_response": "عندك 30 دينار: 20 و10.",
  "display_text": "3andek 30 dinar: 20 w 10.",
  "latency_ms": 1
}
```

#### Champs de la réponse

| Champ | Type | Ce que le mobile en fait |
|---|---|---|
| `spoken_response` | texte | **Le lire à voix haute.** Toujours présent, 2 phrases max. En derja et en arabe, il est écrit **en lettres arabes** (pour la voix arabe d'Android). |
| `display_text` | texte ou null | **L'afficher à l'écran** : arabizi pour la derja, texte français pour le français. S'il est null (arabe), afficher `spoken_response`. |
| `frame_ok` / `frame_hint` | bool / texte | Si `frame_ok` est `false`, `frame_hint` est la consigne de cadrage (déjà copiée dans `spoken_response`) : lire `spoken_response`, puis reprendre une photo. |
| `intent` | texte | `describe`, `read_text`, `money`, `find_object`, `place`, `hazard`, `question` |
| `transcript` | texte ou null | Ce que le backend a compris de l'audio (utile pour déboguer). |
| `objects[]` | liste | `label`, `personal_name` (objet personnel ou null), `clock_position` (9, 10, 11, 12, 1, 2 ou 3 ; 12 = devant), `proximity` (`very_near`, `near`, `far`), `confidence` (0 à 1) |
| `feedback.audio_pan` | -1 à 1 | Placement du bip stéréo : -1 = gauche, 0 = centre, 1 = droite |
| `feedback.haptic_intensity` | 0 à 1 | Intensité de la vibration |
| `hazard` | objet ou null | Danger détecté (`label`, `clock_position`, `proximity`, `confidence`) : **couper la parole en cours** et vibrer fort. |
| `privacy_mode` | bool | `true` = mode secret : mettre la caméra en pause (P1). |
| `uncertainty` | texte ou null | Raison de l'incertitude (déjà dite dans `spoken_response`). |
| `latency_ms` | entier | Temps de traitement côté serveur. |

#### Tester tous les cas en mode maquette

La maquette choisit son scénario d'après des mots-clés dans la question. Ces mots-clés n'existent **que dans la maquette** : le vrai backend comprend n'importe quelle question.

La colonne de droite montre le `display_text` (arabizi) ; `spoken_response` contient la même phrase en lettres arabes.

| Question | `intent` | `display_text` (derja) |
|---|---|---|
| *(aucune)* ou `wasfli` | `describe` | « Fama tawla 3la sa3a 12, 9riba. Fama korsi fergha 3la sa3a 2, 9rib. » |
| `a9ra` / `lis` | `read_text` | « Mektoub « Toilettes Hommes / رجال ». … » + incertitude |
| `chhal 3andi flous` | `money` | « 3andek 30 dinar: 20 w 10. » (lu : « عندك 30 دينار: 20 و10. ») |
| `win sakchi` | `find_object` | « Sakchi 3la sa3a 2, b3id chwaya. » |
| `wasfli el blasa` | `place` | « Enti f 9a3a twila, el beb 3la sa3a 9. … » |
| `fama 7aja 9oddemi` | `hazard` | « Rod balek! 7aja fel 9a3a 3la sa3a 12, 9riba barcha. » + `hazard` rempli |
| toute autre question | `question` | Réponse avec incertitude |
| contient `#flou` | — | `frame_ok: false`, consigne « Ma t7arrekch, n3awed nsawwer. » |

Avec `language=fr` ou `language=ar`, les mêmes scénarios répondent en français ou en arabe. Avec un fichier audio et sans question, la maquette fait comme si l'utilisateur avait dit « وصفلي شنوة فما ».

### POST /api/context/tick (P1, squelette)

Boucle de contexte : le mobile enverra une image toutes les 1 à 2 s. Champs : `image` (obligatoire), `language`, `camera_source`.

```bash
curl http://localhost:8000/api/context/tick -F "image=@photo.jpg" -F "camera_source=glasses"
```

La réponse reprend les champs de `/ask`, sans `intent` ni `transcript`, plus :
- `event` : `none` (rester silencieux), `privacy`, `hazard`, `place` ;
- `interrupt` : `true` = couper la phrase en cours.

Pour l'instant, la réponse est toujours `{"event": "none", "spoken_response": null, ...}`.

## Erreurs

| Code | Cas |
|---|---|
| 422 | Image absente, image qui n'est pas un JPEG ou un PNG, `language` ou `camera_source` invalide |
| 413 | Image de plus de 10 Mo |
| 501 | Clé API présente mais pipeline réel pas encore branché (retirer `VLM_API_KEY` pour revenir en maquette) |

Pour un 422, le détail est dans `detail`. Sur toute erreur, le mobile doit dire une phrase courte (« Ma najjamtech nfhem, 3awed », par exemple) plutôt que rester silencieux.

## Exemple React Native (Expo)

```ts
const form = new FormData();
form.append("image", { uri: photo.uri, name: "frame.jpg", type: "image/jpeg" } as any);
form.append("audio", { uri: recordingUri, name: "question.m4a", type: "audio/m4a" } as any);
form.append("language", "derja");
form.append("camera_source", "phone");

const res = await fetch(`${API_URL}/api/assistant/ask`, { method: "POST", body: form });
const data = await res.json();
// lire data.spoken_response, afficher data.display_text ?? data.spoken_response
```

Ne pas fixer l'en-tête `Content-Type` à la main : `fetch` ajoute lui-même la délimitation (boundary) du multipart.

## Confidentialité

Les images et l'audio sont lus en mémoire puis oubliés : rien n'est écrit sur disque et rien n'est journalisé, à part l'intention, la langue, la source et la latence.
