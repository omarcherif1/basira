# API Basira — v0.7

Contrat entre le mobile et le backend. Les schémas de référence sont dans [backend/app/schemas.py](../backend/app/schemas.py) : toute modification doit être reportée ici.

## Lancer le backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows   (macOS/Linux : source .venv/bin/activate)
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir app
```

(`--reload-dir app` : sans lui, le serveur surveille aussi `.venv` et peut rester bloqué sur l'ancien code après un `pip install`.)

- **Sans `VLM_API_KEY` dans `backend/.env`, le backend tourne en MODE MAQUETTE** : réponses factices réalistes, sans appel à l'IA. C'est le mode à utiliser pour développer le mobile. `/api/health` indique le mode (`mock_mode`).
- **Mode réel :** copier `backend/.env.example` en `backend/.env` et remplir `VLM_*` (Qwen3-VL) et `STT_*` (Whisper). Changer de fournisseur = changer ces variables, sans toucher au code.
- **Dans les deux modes, le Frame Agent est réel** : une photo floue, trop sombre ou surexposée est refusée (`frame_ok: false`) avant toute analyse.
- Documentation interactive (pour essayer les endpoints dans le navigateur) : `http://<IP-du-PC>:8000/docs`.
- **Depuis le téléphone :** le téléphone et le PC doivent être sur le même Wi-Fi. Utiliser l'IP locale du PC (`ipconfig` sur Windows), par exemple `http://192.168.1.6:8000`, jamais `localhost`. Sur Windows, autoriser Python dans le pare-feu (réseau privé) si le téléphone n'arrive pas à se connecter.

## Endpoints

| Méthode | Endpoint | État |
|---|---|---|
| GET | `/api/health` | ✅ |
| POST | `/api/assistant/ask` | ✅ maquette + réel (VLM, Whisper, Frame Agent) |
| POST | `/api/assistant/ask/stream` | ✅ même chose, réponse phrase par phrase (utilisée par l'appli) |
| POST | `/api/assistant/frame` | ✅ photo envoyée dès l'appui, reliée ensuite à l'audio par `request_id` |
| POST | `/api/guide/tick` | ✅ guidage temps réel (détecteur local YOLOE, sans quota) |
| POST | `/api/context/tick` | 🟡 squelette (P1), renvoie toujours `event: "none"` |
| POST | `/api/transcribe` | ✅ transcription seule (prénom à la création du compte) |
| POST | `/api/auth/register` | ✅ création du compte (base SQLite) -> jeton secret |
| GET / PATCH / DELETE | `/api/me` | ✅ profil, derniers lieux, phrase d'accueil ; préférences ; suppression du compte |

### GET /api/health

```bash
curl http://localhost:8000/api/health
```
```json
{"status": "ok", "version": "0.2.0", "mock_mode": true}
```

### POST /api/assistant/ask

Point d'entrée principal : une photo + une question (vocale ou texte). Requête en **multipart/form-data**.

| Champ | Type | Obligatoire | Valeurs |
|---|---|---|---|
| `image` | fichier | oui, sauf avec `request_id` | JPEG ou PNG, 10 Mo max |
| `request_id` | texte | non | photo déjà envoyée à `/api/assistant/frame` (à la place de `image`) |
| `audio` | fichier | non | question vocale (m4a, wav…) |
| `question` | texte | non | question écrite, si pas d'audio |
| `language` | texte | non | `derja` (défaut), `ar`, `fr` |
| `camera_source` | texte | non | `phone` (défaut), `glasses` |
| `session_id` | texte | non | un par lancement de l'appli (8 à 64 caractères) : les **3 derniers échanges** servent de contexte au modèle, pour « zid » (plus de détails), « 3awed » (répète), « w ba3d ? » (et après ?). En mémoire seulement, oubliés après 15 min sans question. |

Sans audio ni question, le backend fait une description de la scène.

Avant le modèle, le détecteur local (YOLOE) cherche des objets courants sur la photo ; leurs **positions mesurées** (heure d'horloge, proximité, confiance ≥ 0,3) sont données au modèle, qui doit les reprendre telles quelles (`latency_steps.detect_wait` : attente du détecteur, 0,5 s au plus).

#### Routeur d'intentions (sans modèle)

Après la transcription, un routeur par **mots-clés** (`backend/app/router.py`, quelques µs, `latency_steps.route`) reconnaît les commandes fréquentes en derja (lettres arabes ou arabizi), en arabe et en français. Les accents, harakat et la ponctuation sont ignorés.

| Intention | Exemples | Effet |
|---|---|---|
| répète | « عاود », « 3awed », « répète », « redis » (la phrase entière, sans autre mot utile) | relit la dernière réponse de la session, **sans appel au modèle ni photo analysée** ; sans réponse précédente : « ما عندي حتى جواب نعاودو. » |
| billets | « فلوس », « دينار », « flous », « billet », « argent » | **Money Agent local** (voir ci-dessous), sans appel Groq ; secours : prompt spécialisé dinars ; `intent` = `money` |
| lecture | « اقرالي », « المكتوب », « a9ra », « lis », « qu'est-ce qui est écrit » | prompt de lecture ; `intent` = `read_text` |
| lieu | « وصفلي », « البلاصة », « وين انا », « wasfli », « décris », « où suis-je » | prompt de description du lieu ; `intent` = `place` |
| (autre) | tout le reste | prompt général, avec l'historique de la session |

#### Money Agent (billets, local)

Les questions d'argent sont traitées par un YOLO26n entraîné sur les billets tunisiens (`ml/billets/`, classes `10, 20, 5, 50`), sur le **processeur du PC**, **sans appel Groq** (`backend/app/money.py`).
- Modèle chargé une fois au démarrage (`best.onnx` si `onnxruntime` est installé, sinon `best.pt`), préchauffé sur une image vide.
- Détection à confiance 0,25 à 800 px, puis suppression des doublons sans tenir compte de la classe (IoU 0,5) : un billet n'est jamais compté deux fois.
- Billet **sûr** : confiance ≥ 0,6, boîte qui ne touche pas le bord (sinon billet coupé) et d'au moins 15 % de l'image (sinon trop loin).
- Réponses : « عندك 30 دينار : ورقة 20 و ورقة 10. », « عندك ورقة 20 دينار. », total sûr puis « فمّا ورقة موش متأكد منها، قرّبها ولا اقلبها. » ; `money` (`notes`, `total`, `unsure`) et `objects` (`banknote 20 TND`, heure, proximité, confiance) remplis.
- Aucun billet ≥ 0,4 : secours vers le prompt dinars de Groq ; si Groq ne répond pas : « ما نشوفش فلوس، قرّب الورقة للكاميرا. ».
- `latency_steps.money_model` : temps du modèle (≈ 50 à 80 ms) ; `money` : étape complète.
- Tester : `backend/.venv/Scripts/python -X utf8 tests/test_money_unit.py` (sans photo ni quota, vérifie aussi qu'une question d'argent ne fait aucun appel Groq) ; sur de vraies photos : `tests/test_money.py` (photos dans `tests/money/` avec `photo.json` `{"total": 30, "billets": [20, 10]}`).

Ordre de priorité : répète > billets > lecture > lieu (« عاود اقرالي » = lecture). Tester : `backend/.venv/Scripts/python tests/test_router.py` (49 phrases) ; latence réelle par intention : `backend/.venv/Scripts/python tests/test_intents.py --pause 40` (serveur lancé, 4 appels au modèle).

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
  "latency_ms": 2140,
  "latency_steps": {"decode": 25, "frame": 8, "stt": 610, "vlm": 1497}
}
```

#### Champs de la réponse

| Champ | Type | Ce que le mobile en fait |
|---|---|---|
| `spoken_response` | texte | **Le lire à voix haute.** Toujours présent, 2 phrases max. En derja et en arabe, il est écrit **en lettres arabes** (pour la voix arabe d'Android). |
| `display_text` | texte ou null | **L'afficher à l'écran** : arabizi pour la derja, texte français pour le français. S'il est null (arabe), afficher `spoken_response`. |
| `frame_ok` / `frame_hint` | bool / texte | Si `frame_ok` est `false`, `frame_hint` est la consigne de cadrage (déjà copiée dans `spoken_response`) : lire `spoken_response`, puis reprendre une photo et **renvoyer la même question** (garder l'audio). L'audio n'est pas transcrit tant que l'image est refusée. |
| `intent` | texte ou null | `describe`, `read_text`, `money`, `find_object`, `place`, `hazard`, `question`. `null` si l'image a été refusée ou en cas d'erreur. |
| `transcript` | texte ou null | Ce que le backend a compris de l'audio (utile pour déboguer). |
| `objects[]` | liste | `label`, `personal_name` (objet personnel ou null), `clock_position` (9, 10, 11, 12, 1, 2 ou 3 ; 12 = devant), `proximity` (`very_near`, `near`, `far`), `confidence` (0 à 1) |
| `feedback.audio_pan` | -1 à 1 | Placement du bip stéréo : -1 = gauche, 0 = centre, 1 = droite |
| `feedback.haptic_intensity` | 0 à 1 | Intensité de la vibration |
| `hazard` | objet ou null | Danger détecté (`label`, `clock_position`, `proximity`, `confidence`) : **couper la parole en cours** et vibrer fort. |
| `privacy_mode` | bool | `true` = mode secret : mettre la caméra en pause (P1). |
| `uncertainty` | texte ou null | Raison de l'incertitude (déjà dite dans `spoken_response`). |
| `success` | bool | `false` si le modèle ou la reconnaissance vocale a échoué : `spoken_response` contient alors une phrase d'excuse à lire (« réessaie »). |
| `latency_ms` | entier | Temps total de traitement côté serveur. |
| `latency_steps` | objet | Temps par étape en ms : `decode`, `frame`, `stt` (si audio), `vlm` (mode réel). |
| `guide` | objet ou null | Non null quand la personne veut aller vers quelque chose (« je veux sortir », « me laver les mains »…) : `target` (nom anglais pour le détecteur, ex. `door`) et `name` (nom à prononcer, ex. « الباب »). Lire `spoken_response` jusqu'au bout, puis lancer la boucle `/api/guide/tick`. |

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

### POST /api/assistant/ask/stream

Mêmes champs que `/api/assistant/ask`, mais la réponse arrive **en flux** (`application/x-ndjson`, une ligne JSON par événement) pour que la voix commence dès la première phrase. `/api/assistant/ask` ne change pas : les clients sans streaming continuent de l'utiliser.

| Événement | Contenu | Quand |
|---|---|---|
| `{"type": "sentence", "text": "...", "language": "derja"}` | Une phrase de `spoken_response`, à lire tout de suite (les suivantes se mettent à la file) | Dès qu'elle est complète dans la sortie du modèle |
| `{"type": "final", "response": {...}}` | La réponse complète, exactement comme `/api/assistant/ask` | À la fin |
| `{"type": "error"}` | Échec inattendu côté serveur | À la place de `final` |

- Sans aucun `sentence` (image floue ou sombre, audio non compris, maquette, échec du modèle), lire `final.response.spoken_response`.
- Les phrases mises bout à bout donnent `spoken_response` (aux espaces près).
- Les erreurs d'entrée (image absente, illisible, trop lourde) renvoient toujours un code HTTP 4xx **avant** le flux.
- `latency_steps.first_sentence` : ms entre la réception de la requête et la première phrase prête.

```bash
curl -N -X POST http://localhost:8000/api/assistant/ask/stream -F "image=@photo.jpg" -F "question=<question.txt" -F "language=derja"
```

Comparer les modes (temps jusqu'à la première phrase) : `backend/.venv/Scripts/python -X utf8 tests/test_stream.py --modes ask,stream,prefetch`.

### POST /api/assistant/frame

L'appli prend la photo **dès l'appui** et l'envoie ici pendant que la personne parle ; au relâchement, elle n'envoie que l'audio à `/api/assistant/ask/stream` (ou `/ask`) avec le même `request_id` et **sans** `image`.

| Champ (multipart) | Type | Rôle |
|---|---|---|
| `image` | fichier | Photo JPEG ou PNG |
| `request_id` | texte | Identifiant choisi par l'appli (8 à 64 caractères : lettres, chiffres, `-`, `_`) |
| `camera_source` | `phone` | Source de l'image |

- Le serveur prépare la photo tout de suite (décodage, Frame Agent, image réduite pour le modèle), puis lance YOLOE ; la question n'attend jamais YOLOE.
- Réponse : `{"request_id": "...", "frame_ok": true, "latency_ms": 70}` (`latency_ms` = photo prête).
- **L'audio arrive avant la photo :** `/ask` attend la photo jusqu'à 10 s (`latency_steps.frame_wait`), sinon 422 « Photo introuvable ».
- La photo reste **en mémoire seulement**, 60 s au plus, et sert une seule fois.
- `/ask` et `/ask/stream` acceptent toujours `image` directement (contrat inchangé) ; il faut l'un ou l'autre.

```bash
curl -X POST http://localhost:8000/api/assistant/frame -F "image=@photo.jpg" -F "request_id=essai-0001"
curl -N -X POST http://localhost:8000/api/assistant/ask/stream -F "request_id=essai-0001" -F "question=<question.txt" -F "language=derja"
```

### POST /api/guide/tick

Une image de la boucle de guidage (environ une par seconde). Analysée par le **détecteur local** du serveur (YOLOE-26, carte graphique) : pas d'appel au VLM, donc pas de quota, ~30 ms par image.

| Champ | Type | Obligatoire | Valeurs |
|---|---|---|---|
| `image` | fichier | oui | JPEG ou PNG |
| `target` | texte | oui | `guide.target` reçu de `/api/assistant/ask` (nom anglais simple) |
| `name` | texte | oui | `guide.name` reçu de `/api/assistant/ask` |
| `language` | texte | non | langue de la réponse de `/api/assistant/ask` |
| `camera_source` | texte | non | `phone` (défaut), `glasses` |

Réponse : `event`, `spoken` (phrase courte), `interrupt`, `target` et `obstacle` (objets détectés ou null), `feedback`, `latency_ms`.

| `event` | Sens | Exemple (derja) |
|---|---|---|
| `searching` | cible pas vue | « دور بشوية بشوية. » |
| `turn` | cible vue sur le côté | « الباب على ساعة 11، دور شوية على يسارك. » |
| `ahead` | cible devant | « الباب قدّامك، امشي. » |
| `arrived` | cible très proche devant : **arrêter le guidage** | « وصلت، الباب قدّامك قريب برشا. » |
| `obstacle` | obstacle très proche devant, `interrupt: true` : **couper la parole** et vibrer | « ردّ بالك، كرسي قدّامك. » |

Le mobile ne répète pas la même phrase (rappel toutes les 5 s), s'arrête sur `arrived`, sur un appui court, ou après 2 min.

```bash
curl -X POST http://localhost:8000/api/guide/tick -F "image=@salle.jpg" -F "target=door" --form-string "name=الباب" -F "language=derja"
```

Installation du détecteur : voir `backend/requirements.txt` (torch avec CUDA si carte NVIDIA). Sans lui, cet endpoint répond 503 et le reste fonctionne.

### POST /api/context/tick (P1, squelette)

Boucle automatique : ne doit **jamais** appeler le modèle vision (quota), seulement le détecteur local.

Boucle de contexte : le mobile enverra une image toutes les 1 à 2 s. Champs : `image` (obligatoire), `language`, `camera_source`.

```bash
curl http://localhost:8000/api/context/tick -F "image=@photo.jpg" -F "camera_source=glasses"
```

La réponse reprend les champs de `/ask`, sans `intent` ni `transcript`, plus :
- `event` : `none` (rester silencieux), `privacy`, `hazard`, `place` ;
- `interrupt` : `true` = couper la phrase en cours.

Pour l'instant, la réponse est toujours `{"event": "none", "spoken_response": null, ...}`.

### POST /api/transcribe

Transcription seule, sans photo ni modèle vision : sert à l'écran « Prénom » de la création du compte. Champ : `audio` (obligatoire, 5 Mo maximum).

```bash
curl http://localhost:8000/api/transcribe -F "audio=@voix.m4a"
```

Réponse : `{"text": "..."}` (texte vide si rien n'est entendu). En mode maquette : `{"text": "Amine"}`. Erreur de Whisper : 503. Le texte n'est jamais journalisé (seulement `heard: true/false`).

### Compte et mémoire (base SQLite)

Base `backend/data/basira.db` (ignorée par git, chemin modifiable avec `BASIRA_DB`), code dans `backend/app/db.py`. Tables : `users`, `places` (5 derniers lieux), `personal_objects` (table prête, fonction en perspective).

- `POST /api/auth/register` (formulaire : `name`, `language`, `voice_speed` = `slow` | `normal` | `fast`) -> `{"user_id": 1, "token": "..."}`. Le jeton n'est donné qu'une fois ; la base n'en garde que l'empreinte SHA-256. Pas de mot de passe : sur le téléphone, l'empreinte ou le code déverrouille le jeton.
- En-tête `Authorization: Bearer <jeton>` sur `/api/assistant/ask` et `/ask/stream` (facultatif) : après une réponse réussie, le type de lieu (`place_type`) est mémorisé, avec la description si la personne a demandé de décrire le lieu. Jamais l'image, l'audio, le texte de la question, ni une réponse `sensitive: true`. Un jeton absent ou inconnu ne bloque jamais l'assistant (réponse normale, sans mémoire).
- `GET /api/me` -> `name`, `preferred_language`, `voice_speed`, `last_place`, `recent_places`, `personal_objects`, `welcome` (« عسلامة أمين، أنا بصيرة. آخر مرة كنت في قاعة حاسوب، اليوم. », ou `null`). `PATCH /api/me` (formulaire : `language`, `voice_speed`) change les préférences. `DELETE /api/me` supprime le compte et tout ce qui est mémorisé. Sans jeton valide : 401.

```bash
curl -X POST http://localhost:8000/api/auth/register -F name=Amine -F language=fr
curl http://localhost:8000/api/me -H "Authorization: Bearer <jeton>"
```

Nouveaux champs de la réponse de `/ask` : `place_type` (type de lieu, dans la langue de la réponse) et `sensitive`.

## Frame Agent (cadrage)

Avant tout appel au modèle (< 50 ms, OpenCV) :

| Problème | Mesure | Seuil de départ | Consigne (derja, `display_text`) |
|---|---|---|---|
| Trop sombre | luminosité moyenne | < 40 / 255 | « Edhaw dh3if barcha, 9arreb l blasa fiha dhaw. » |
| Surexposée | luminosité moyenne | > 225 / 255 | « Fama barcha dhaw, baddel ezzawya chwaya. » |
| Floue ou bougée | netteté (variance du Laplacien, 90e centile sur 16 tuiles) | < 100 | « Ma t7arrekch, n3awed nsawwer. » |

Seuils à calibrer avec de vraies photos du téléphone : `tests/test_vlm.py` affiche la netteté et la luminosité de chaque photo. Ils sont dans `backend/app/frame.py`.

## Tester le modèle sur des photos

Mettre des photos dans `tests/photos/` (JPEG ou PNG), backend lancé, puis depuis la racine du dépôt :

```bash
backend/.venv/Scripts/python tests/test_vlm.py                                   # description de chaque photo
backend/.venv/Scripts/python tests/test_vlm.py --question "شنوة فما قدّامي؟"      # même question pour toutes
backend/.venv/Scripts/python tests/test_vlm.py --language fr --url http://192.168.1.6:8000
```

Pour une question propre à une photo : `salle.txt` à côté de `salle.jpg`. Le script affiche pour chaque photo la réponse lue et affichée, les objets, le doute et la latence par étape.

**Comparer les modèles** (sans serveur, environ 35 s par appel pour rester sous le quota) : `backend/.venv/Scripts/python -X utf8 tests/compare_models.py --runs 2`. Le script trouve les modèles de la clé qui acceptent une image, les essaie à 1024, 768 et 1280 px et avec raisonnement, puis donne un tableau : temps jusqu'à la 1re phrase, mots marocains, arabizi, heures d'horloge justes, texte lu. Fiche facultative `salle.json` à côté de `salle.jpg` (question, prompt du routeur, heures et texte attendus : voir l'en-tête du script).

Choix du 12/12 : **`qwen/qwen3.8-27b`, 1024 px, sans raisonnement**. C'est le seul modèle vision de la clé Groq gratuite ; 768 ou 1280 px ne changent ni les tokens facturés ni la qualité mesurée, et le raisonnement n'apporte rien de mesurable.

## Erreurs

| Code | Cas |
|---|---|
| 422 | Image absente, illisible, ou qui n'est pas un JPEG ou un PNG ; `language` ou `camera_source` invalide |
| 413 | Image de plus de 10 Mo |

Pour un 422, le détail est dans `detail`. Sur toute erreur, le mobile doit dire une phrase courte (« Ma najjamtech nfhem, 3awed », par exemple) plutôt que rester silencieux.

**Pannes des services (Groq)** : la réponse reste un 200 avec `success: false` et la phrase de secours « صار مشكل توّا، عاود بعد شوية. » (`display_text` : « Sar mochkel tawa, 3awed ba3d chwaya. »), dans la langue demandée.

| Panne | Délai avant la phrase de secours |
|---|---|
| Clé invalide (401) | immédiat (< 1 s) |
| Serveur injoignable | 3 s au plus (connexion) |
| Pas de réponse du VLM / de Whisper | `VLM_TIMEOUT` = 10 s / `STT_TIMEOUT` = 6 s (en streaming : 10 s sans nouveau morceau) |
| Claude indisponible (si `ANTHROPIC_API_KEY`) | erreur, quota, réseau ou refus avant la première phrase : la même question passe à Groq (puis Gemini), sans rien dire de plus |
| Quota Groq (429) | nouvelle tentative seulement si `retry-after` < 2 s (une seule) ; sinon **secours Gemini** (`gemini-3.5-flash-lite`, si `GEMINI_API_KEY` est remplie) ; sinon, tout de suite : « استنى شوية وعاود. » |
| Groq injoignable ou erreur 5xx | même secours Gemini, s'il est configuré |
| Modèle déjà occupé par une autre question | la question attend son tour (4 s au plus, une seule en attente) ; sinon, tout de suite : « استنى شوية وعاود. » |
| Sortie du modèle coupée (`VLM_MAX_TOKENS` = 400) | si « spoken » est complet il est gardé, sinon la phrase de secours ; jamais de JSON brut lu à voix haute |

Vérifier ces cas (sans quota) : `backend/.venv/Scripts/python -X utf8 tests/test_errors.py`.

**Quota Groq gratuit** (le principal risque pour la démo) : 8 000 tokens/min et **200 000 tokens/jour** (fenêtre glissante) pour le VLM ; une question coûte 3 000 à 4 000 tokens, soit environ 50 questions par jour.
- Jamais plus d'une requête au modèle vision à la fois (`clients.VLM_GATE`), `latency_steps.vlm_queue` = attente dans la file.
- Les boucles automatiques (`/api/context/tick`, `/api/guide/tick`) n'appellent **jamais** le modèle : seulement YOLOE en local. Le modèle n'est appelé que sur une question de l'utilisateur.
- Chaque ligne `perf` du journal donne les compteurs des 60 dernières secondes : `groq_vlm_1min`, `groq_stt_1min`, `groq_429_1min`, `groq_tokens_1min` (tokens du VLM, à garder sous 8 000).
- Vérifier (sans quota) : `backend/.venv/Scripts/python -X utf8 tests/test_quota.py`.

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

Les images et l'audio sont lus en mémoire puis oubliés : rien n'est écrit sur disque et rien n'est journalisé, à part l'intention, la langue, la source et la latence. La base SQLite ne contient que le compte (prénom, préférences, empreinte du jeton) et les 5 derniers types de lieu : `DELETE /api/me` efface tout.
