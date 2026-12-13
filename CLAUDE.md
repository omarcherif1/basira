# Basira (بصيرة) — contexte pour Claude

Projet de hackathon **Dauphine 2026 – AI for Inclusion** (équipe 10). **Dépôt : dimanche 13 décembre, 11h–12h.** Gel des fonctionnalités : samedi 18h.

Sources de vérité, à relire en cas de doute :
- [docs/cahier-des-charges.md](docs/cahier-des-charges.md) : quoi construire (priorités en section 3, API en section 6, base de données en section 7).
- [docs/workflow.md](docs/workflow.md) : comment le construire (Context Agent en section 5, prompt de base en section 6, tests en section 7).
- Les fichiers `.docx` d'origine sont dans `docs/` ; les `.md` en sont la conversion.

## Le produit

Assistant visuel **vocal** pour personnes aveugles et malvoyantes en Tunisie. Trois utilités : **sécurité** (alertes d'obstacles), **autonomie** (comprendre n'importe quel lieu), **confidentialité** (mode secret).

- **Produit cible :** lunettes connectées avec caméra Wi-Fi (`GET /capture` → JPEG, `GET /status` → JSON).
- **Décision du 12/12 : les lunettes sont une PERSPECTIVE.** Ni simulateur ni bascule pour le hackathon ; l'étape 0 de la démo est retirée. Le prototype utilise uniquement la caméra du téléphone. Ne jamais prétendre avoir des lunettes physiques, et ne pas travailler sur `glasses-sim/` sans nouvelle décision.
- **Interaction 100 % vocale**, derja tunisienne par défaut, arabe et français aussi. On répond dans la langue de la question. Un seul geste à l'écran : appui long n'importe où pour parler.
- **Assistant généraliste :** aucun lieu, objet ou scénario codé en dur. Salle de formation, toilettes, distributeur et billets ne sont que des exemples : on utilise des prompts et des agents génériques.
- **Mode maquette :** sans `VLM_API_KEY`, le backend renvoie des réponses factices (`backend/app/mock.py`). Les mots-clés et scénarios de `mock.py` ne servent **qu'à la maquette** : ne jamais les réutiliser ni s'en inspirer dans la vraie logique, qui reste générique.
- **Pas de modes à choisir.** Le **Context Agent** décide seul selon ce que voit la caméra (ordre de priorité : confidentialité > danger > réponse à une question > nouveau lieu). La voix sert à poser des questions et à forcer le mode secret.
- **Mode secret :** caméra en pause pendant la saisie d'un code, aucune image capturée, envoyée ou stockée. Aucun code, solde ou numéro de carte n'est jamais stocké ni journalisé.

## Règles pour les réponses de l'IA (non négociables)

1. **2 phrases maximum.** L'essentiel d'abord ; les détails seulement si l'utilisateur dit « zid ».
2. **Positions en heures d'horloge** (12 h = devant, de 9 h à 3 h). Proximité : « très proche / proche / loin » (`very_near` / `near` / `far`).
3. **Jamais de mètres**, jamais d'instruction de déplacement chiffrée (« avance de 3 pas »).
4. **Personnes jamais décrites** (ni âge, ni apparence, ni identité) : dire seulement « une personne » ou « une chaise occupée ».
5. **Incertitude toujours annoncée** sous le seuil de confiance.
6. Code, carte bancaire, pièce d'identité : ne lire aucun numéro, signaler « information sensible ».
7. **Écriture :** `spoken_response` (lu par la voix arabe d'Android) écrit la derja **en lettres arabes**, jamais en arabizi. Le champ optionnel `display_text` sert à l'écran : arabizi pour la derja, texte français pour le français, `null` pour l'arabe (le mobile affiche alors `spoken_response`).

Le prompt de base de référence se trouve dans la section 6 de `docs/workflow.md` ; sa version en service est `backend/app/prompts.py` (prompt unique et générique, sortie JSON).

## Stack

| Dossier | Contenu |
|---|---|
| `mobile/` | React Native + Expo (TypeScript), testé dans Expo Go sur Android |
| `backend/` | Python, FastAPI, Pydantic, OpenCV ; LangGraph plus tard (orchestrateur) |
| `glasses-sim/` | Flask + OpenCV : `/capture` (JPEG webcam) et `/status` (état, batterie simulée) |
| `ml/` | Notebooks YOLO, dataset des billets TND, embeddings |
| `tests/` | Jeux de test, scripts de latence |
| `docs/` | Cahier des charges, workflow, pitch |

- **IA :** Qwen3-VL via une API compatible OpenAI (description, lecture de texte, questions) ; YOLO26n (détection générale + fine-tuning billets TND) ; Whisper via une API compatible OpenAI (reconnaissance vocale).
- **Stockage :** SQLite, images jamais conservées par défaut.
- Structure de `backend/app/` (à plat, un fichier par brique) : `main.py` (routes FastAPI), `schemas.py` (contrat d'API, reporté dans `docs/API.md`), `config.py` (.env), `frame.py` (Frame Agent OpenCV), `prompts.py`, `vlm.py` (client VLM), `stt.py` (Whisper), `assistant.py` (pipeline réel), `spatial.py`, `mock.py` (maquette), `detector.py` (YOLOE-26 local, vocabulaire ouvert), `money.py` (**Money Agent local** : YOLO26n entraîné sur les billets TND, `ml/billets/`, sur le processeur, sans appel Groq ; secours Groq seulement si aucun billet ≥ 0,4), `guide.py` (guidage temps réel `/api/guide/tick` : détecteur seul, sans VLM ni quota) `prefetch.py` (photo envoyée dès l'appui sur `/api/assistant/frame`, reliée à l'audio par `request_id`, en mémoire seulement) et `db.py` (**base SQLite** `backend/data/basira.db` : comptes avec jeton haché, 5 derniers lieux, table des objets personnels prête mais fonction en perspective ; endpoints `/api/auth/register` et `/api/me`).
- **Modèles :** si `ANTHROPIC_API_KEY` est remplie, VLM principal = Claude `claude-sonnet-5-5` (payant, réflexion coupée, prompt système en cache), avec Groq puis Gemini en relais s'il est indisponible. Sinon, gratuits uniquement : VLM = Groq `qwen/qwen3.8-27b` (quota ≈ 2 questions photo/min), secours automatique Gemini `gemini-3.5-flash-lite` (offre gratuite, `GEMINI_API_KEY`) si Groq renvoie 429 ou est injoignable, STT = Groq Whisper, détecteur = YOLOE sur la carte graphique du PC, billets = YOLO26n local sur le processeur (aucun quota). Le VLM choisit la cible du guidage (`guide.target`) une seule fois ; la boucle n'utilise que le détecteur.
- Lancer : `cd backend && .venv/Scripts/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir app` (sans `--reload-dir app`, le rechargement surveille `.venv` et se bloque).
- Tester le modèle sur des photos : `backend/.venv/Scripts/python tests/test_vlm.py` (photos dans `tests/photos/`).
- Images redimensionnées à 1024 px (côté le plus long) avant l'envoi au VLM.
- Mobile (Expo SDK 58, modules Expo Go uniquement : expo-camera, expo-audio, expo-speech, expo-haptics, expo-local-authentication, expo-secure-store) : `App.tsx` (aiguillage création du compte → connexion → assistant), `src/Onboarding.tsx` + `src/Login.tsx` (écrans du design, compte dans SecureStore via `src/account.ts`, avec le jeton du serveur ; accueil avec le dernier lieu, empreinte via `src/auth.ts`), `src/prefs.ts` (langue et vitesse de voix choisies), `src/config.ts` (**seul** fichier de config : URL du backend, langue préférée), `src/frame.ts` (`getFrame()`), `src/api.ts`, `src/speech.ts` (voix + messages). Lancer : `cd mobile && npx expo start`, puis scanner le QR code avec Expo Go. Toujours `npx expo install` pour ajouter un module, puis `npx tsc --noEmit` et `npx expo lint`.
- **Mobile : toute l'appli lit ses images via une seule fonction `getFrame()`.** En P0, elle ne lit que la caméra du téléphone ; la connexion aux lunettes (P1) viendra s'y brancher sans rien refactorer. Ne jamais appeler la caméra directement ailleurs.

## Priorités (strictes)

- **P0 :** interaction vocale multilingue, guidage au cadrage (flou, sombre, coupé), description de scène + Mode Lieu, lecture de texte arabe/français, reconnaissance des billets en dinars.
- **P1 :** Context Agent, Mode Sécurité, mode confidentiel, heures d'horloge + son stéréo + vibrations, « Mes objets », mémoire.
- **Perspectives (hors hackathon) :** lunettes connectées + bascule, « Mes objets », mémoire, Depth Anything, hors ligne, orchestrateur LangGraph.
- **P2 :** profondeur détaillée, hors ligne (TFLite), préférences avancées.

**Jamais de P1 tant que le P0 ne marche pas de bout en bout sur le téléphone.** Premier jalon : question vocale → photo → description → réponse vocale.

## Budget de latence

Alerte de danger < 1 s · cadrage < 0,5 s · billets et objets < 2 s · lecture et description < 4 s · question ouverte < 6 s. Journaliser le temps de chaque étape.

## Règles de travail

1. **Une étape à la fois.** Tester chaque endpoint avant de passer à la suite, et expliquer à l'utilisateur comment le tester lui-même (commande `curl` ou étapes précises).
2. **Contrat d'API d'abord :** schémas Pydantic de `/api/assistant/ask` (et `/api/context/tick` en P1), puis une maquette pour que le mobile avance sans attendre les modèles.
3. **Secrets :** clés API dans `.env`, jamais commitées ; tenir `.env.example` à jour. Les clés restent côté serveur, jamais dans l'appli mobile.
4. **Code simple et lisible :** c'est un prototype de hackathon, pas d'abstraction ni d'architecture inutile.
5. La branche `main` doit toujours être démontrable.
6. Langue de travail avec l'utilisateur : **français**.
