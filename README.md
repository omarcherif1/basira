# Basira (بصيرة)

**Assistant visuel vocal pour les personnes aveugles et malvoyantes en Tunisie.**
Projet du hackathon **Dauphine 2026 – AI for Inclusion** (équipe 10).

On pose une question à voix haute, en derja tunisienne, en arabe ou en français. Basira regarde par la caméra du téléphone et répond à voix haute, dans la langue de la question, en deux phrases au maximum.

> Appui long n'importe où sur l'écran pour parler : c'est le seul geste à connaître.

Basira répond à trois besoins :

- **Sécurité :** signaler un obstacle avant qu'il soit trop tard.
- **Autonomie :** comprendre un lieu, lire un panneau ou un document, compter ses billets, sans accompagnant.
- **Confidentialité :** aucune image n'est conservée, et aucun numéro de carte, code ou solde n'est jamais lu ni enregistré.

---

## Ce que nous avons construit

### Une interaction 100 % vocale

- **Questions à la voix :** reconnaissance vocale avec Whisper, aidée d'une liste de mots tunisiens. Un enregistrement vide n'est jamais envoyé.
- **Réponse dans la langue de la question :**
  - la derja est lue en lettres arabes par la voix d'Android ;
  - l'écran l'affiche en arabizi.
- **Une voix qui démarre vite :**
  - la réponse arrive phrase par phrase et la voix commence dès la première ;
  - un son d'attente local se lance au relâchement du doigt ;
  - la photo part dès l'appui, avant même la fin de la question.
- **Commandes « عاود / 3awed »** (répéter) et **« zid »** (plus de détails).

### Une vision générique

Aucun lieu, objet ou scénario n'est codé en dur.

- **Description de scène et Mode Lieu :** « وصفلي البلاصة » décrit l'endroit.
- **Tour de la salle :** l'utilisateur tourne sur lui-même et l'appli prend une photo tous les 45° grâce aux capteurs du téléphone.
- **Lecture de texte** en arabe et en français : panneaux, documents, étiquettes.
- **Billets en dinars (5, 10, 20, 50 DT) :** reconnus par un **modèle YOLO26n entraîné par l'équipe**, qui tourne en local sur le processeur, sans appel à une API. Le modèle vision ne sert de secours que si aucun billet n'est reconnu avec assez de confiance.
- **Guidage en temps réel** vers un objet demandé (« وين الباب ? ») : le détecteur local YOLOE donne la position en heures d'horloge et la proximité.
- **Questions sans rapport avec l'image** (heure, date, culture générale) : Basira répond à la question au lieu de décrire la caméra. Pour la météo et l'actualité, elle dit honnêtement qu'elle n'a pas accès à Internet.
- **Contrôle du cadrage (Frame Agent, OpenCV) :** une photo floue, trop sombre ou surexposée est refusée et l'utilisateur est guidé pour la refaire.
- **Routeur d'intentions par mots-clés :** il répond en moins de 300 ms, sans appel à un modèle, pour choisir le bon traitement (billets, lecture, description, répétition…).

### Des règles de réponse, inscrites dans le prompt et vérifiées par des tests

1. **Deux phrases au maximum**, l'essentiel d'abord.
2. **Positions en heures d'horloge** (« على ساعة 3 ») et proximité « très proche / proche / loin ».
3. **Jamais de mètres**, ni d'instruction de déplacement chiffrée.
4. **Les personnes ne sont jamais décrites :** on dit seulement « une personne ».
5. **L'incertitude est toujours annoncée.**
6. **Information sensible** (carte bancaire, code, pièce d'identité) : aucun numéro n'est lu.

### Les comptes et la mémoire

- **Création du compte à la voix :** l'utilisateur dit son prénom puis choisit sa langue et la vitesse de la voix.
- **Connexion par empreinte digitale :** le compte est gardé dans le stockage sécurisé du téléphone.
- **Base SQLite :**
  - jeton secret, stocké haché côté serveur ;
  - préférences de l'utilisateur ;
  - **5 derniers lieux visités**.
- **Accueil personnalisé** au lancement, par exemple : « عسلامة، أنا بصيرة. آخر مرة كنت في قاعة حاسوب، اليوم. »

### Des modèles robustes et sans coupure

| Rôle | Modèle |
|---|---|
| Vision (principal, si une clé est fournie) | Claude Sonnet 5.5, avec le prompt système en cache |
| Vision (gratuit) | Groq `qwen/qwen3.8-27b` |
| Vision (secours automatique) | Gemini `gemini-3.5-flash-lite` |
| Voix → texte | Whisper (Groq) |
| Détection d'objets | YOLOE, en local |
| Billets en dinars | YOLO26n entraîné par l'équipe, en local |

- **Relais automatique :** quand un fournisseur est saturé ou injoignable, le suivant prend le relais sans que l'utilisateur s'en aperçoive.
- **Sans aucune clé**, le backend tourne en **mode maquette**, ce qui permet de développer le mobile sans dépendre de l'IA.

---

## Architecture

```
Téléphone (Expo / React Native)                 PC (FastAPI)
┌─────────────────────────────┐                ┌──────────────────────────────────────┐
│ appui long → micro + photo  │ ── HTTP ──▶    │ Frame Agent (OpenCV) : flou, sombre  │
│ getFrame() : seule source   │                │ Whisper : voix → texte               │
│   d'images de l'appli       │                │ Routeur d'intentions (mots-clés)     │
│ voix Android (expo-speech)  │ ◀── phrases ── │ Money Agent (YOLO26n local)          │
│ empreinte, SecureStore      │                │ YOLOE local : positions, guidage     │
└─────────────────────────────┘                │ VLM : Claude → Groq → Gemini         │
                                               │ SQLite : comptes, derniers lieux     │
                                               └──────────────────────────────────────┘
```

| Dossier | Contenu |
|---|---|
| [`mobile/`](mobile/) | Appli Expo (TypeScript), testée dans Expo Go sur Android |
| [`backend/`](backend/) | API FastAPI : un fichier par brique dans `backend/app/` |
| [`ml/billets/`](ml/billets/) | Modèle YOLO26n des billets tunisiens (`best.pt`, `best.onnx`) |
| [`tests/`](tests/) | Tests hors ligne (routeur, base, erreurs, quota, arabe) et scripts de test sur photos |
| [`docs/`](docs/) | Cahier des charges, workflow, [contrat d'API](docs/API.md) |

---

## Lancer le projet

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux : source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env            # puis remplir les clés (facultatif : sans clé = mode maquette)
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload --reload-dir app
```

Pour vérifier que le serveur répond : `curl http://localhost:8000/api/health`. La documentation interactive est sur `http://<IP-du-PC>:8000/docs`.

### Mobile

1. Mettre l'IP locale du PC dans [`mobile/src/config.ts`](mobile/src/config.ts). Le téléphone doit être sur le même Wi-Fi que le PC.
2. Lancer l'appli :

   ```bash
   cd mobile
   npm install
   npx expo start
   ```

3. Scanner le QR code avec **Expo Go** sur Android.

### Tests

```bash
backend/.venv/Scripts/python tests/test_router.py     # routeur d'intentions
backend/.venv/Scripts/python tests/test_db.py         # comptes et derniers lieux
backend/.venv/Scripts/python tests/test_errors.py     # pannes de fournisseurs et relais
backend/.venv/Scripts/python tests/test_quota.py      # protection du quota
backend/.venv/Scripts/python tests/test_vlm.py        # modèle vision sur les photos de tests/photos/
```

---

## Confidentialité

- **Aucune image n'est conservée :** les photos restent en mémoire le temps de la réponse.
- **Aucun contenu dans les journaux :** ni question, ni réponse, ni image. Les journaux ne contiennent que des temps et des identifiants.
- **Les lieux sensibles ne sont jamais enregistrés** dans l'historique. Cela couvre les cartes, les codes, les documents et le mode confidentiel.
- **Les clés API restent sur le serveur**, dans `backend/.env`, qui n'est jamais commité. L'appli mobile n'en contient aucune.
- **Suppression du compte :** l'utilisateur peut supprimer son compte et toutes ses données avec `DELETE /api/me`.

---

## Perspectives

Ce que nous n'avons pas eu le temps de faire pendant le hackathon, et la suite du projet :

- **Lunettes connectées.** C'est le produit cible : une caméra Wi-Fi sur les lunettes, les mains libres, et le téléphone dans la poche. Toute l'appli lit déjà ses images par une seule fonction, `getFrame()`, à laquelle les lunettes viendront se brancher sans réécriture.
- **Mode Sécurité (Context Agent).** L'agent analyserait la caméra en continu et alerterait d'un danger en moins d'une seconde, avec un son stéréo et une vibration plus forte quand l'obstacle est proche. La priorité serait : confidentialité > danger > réponse > nouveau lieu. Le point d'entrée `/api/context/tick` existe déjà.
- **Mode confidentiel.** La caméra se mettrait en pause, sur commande vocale, pendant la saisie d'un code au distributeur.
- **« Mes objets ».** L'utilisateur apprendrait à Basira à reconnaître ses propres objets (sa canne, ses clés, son sac), puis lui demanderait où ils sont. La table est déjà prête dans la base.
- **Mémoire des observations.** Basira se souviendrait de ce qu'elle a vu, par exemple : « où j'ai posé mes lunettes ? ».
- **Profondeur.** Avec Depth Anything, Basira estimerait finement la distance des obstacles, toujours annoncée en « très proche / proche / loin ».
- **Mode hors ligne.** Un modèle embarqué sur le téléphone (TFLite) prendrait les fonctions essentielles quand il n'y a pas de réseau.
- **Billets.** Le jeu de données serait enrichi (billets pliés, usés, de dos, autres séries) et les pièces de monnaie ajoutées.
- **Orchestrateur multi-agents** (LangGraph), pour les questions qui demandent plusieurs étapes.
- **Tests avec des utilisateurs aveugles et malvoyants en Tunisie**, avec des associations, pour ajuster la voix, le vocabulaire derja et les réglages.

---

*Hackathon Dauphine 2026 – AI for Inclusion, équipe 10.*
