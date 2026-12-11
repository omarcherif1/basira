# WORKFLOW DE RÉALISATION

# BASIRA (بصيرة)

**See beyond sight – voir au-delà du regard**

**Plan de travail de l'Équipe 10, du vendredi 21h au dépôt du dimanche 11h. Document compagnon du cahier des charges v3.**

**Événement :** Hackathon Dauphine 2026 – AI for Inclusion

**Dépôt :** dimanche 13 décembre, 11h–12h · **Jury :** 13h–16h à la Tour EY

**Temps disponible :** environ 38 heures

## 0. Les règles du jeu

Ces règles s'appliquent à toutes les décisions prises pendant le hackathon. En cas de doute, on revient ici.

- **La branche main est toujours démontrable.** On n'y fusionne que du code qui marche de bout en bout.
- **Priorités strictes : P0, puis P1, puis P2.** On ne commence une priorité que lorsque la précédente fonctionne sur le téléphone.
- **Gel des fonctionnalités le samedi à 18h.** Ensuite : uniquement corrections, tests, vidéo et pitch.
- **Assistant généraliste.** Aucun lieu, objet ou scénario codé en dur : des prompts et des agents génériques. Les cas de la démo ne sont que des exemples.
- **Pas de mode à choisir pour l'utilisateur.** Le Context Agent décide seul du comportement selon ce que voit la caméra ; la voix sert à poser des questions et à forcer le mode secret.
- **Produit présenté = lunettes connectées, prototype = téléphone.** Le module de connexion aux lunettes est réellement développé et testé avec un simulateur ; on ne prétend jamais avoir de lunettes physiques.
- **Trois utilités à rendre visibles partout :** sécurité, autonomie, confidentialité.
- **Réponse rapide, courte, honnête.** Une phrase utile d'abord, l'incertitude toujours annoncée.

## 1. Organisation de l'équipe

### 1.1. Rôles

| **Membre** | **Rôle** | **Responsable de** |
|---|---|---|
| M1 | Architecte IA et agents | Context Agent, routeur d'intention, orchestrateur LangGraph, Safety Agent, Privacy Guard, prompts (derja, lieux) |
| M2 | Computer Vision | YOLO (général + billets TND), Frame Agent, Hazard Agent, Spatial Agent (heures d'horloge), embeddings « Mes objets » |
| M3 | Backend, données et voix | FastAPI, contrat d'API, serveur de maquette (mock), simulateur de lunettes, SQLite, mémoire, reconnaissance vocale, latence |
| M4 | Mobile | App Expo : source de caméra interchangeable, connexion lunettes + bascule auto, caméra, micro, synthèse vocale, son stéréo, vibrations, TalkBack |
| M5 | Intégration, tests, impact, pitch | Collecte des billets, jeux de test, tests de généralisation, chiffres INS, contact association, vidéo de secours, pitch deck |

### 1.2. Rituels

- **Point de synchronisation de 10 minutes** à chaque jalon (voir section 3) : ce qui marche, ce qui bloque, décision go/no-go.
- **Un canal unique** (groupe WhatsApp ou Discord) avec trois messages épinglés : lien du dépôt Git, URL du backend, état du tableau des tâches.
- **Tableau de tâches simple** (Trello, GitHub Projects ou un tableau sur papier) : À faire / En cours / Fait / Bloqué.
- **Bloqué depuis plus de 30 minutes = on le dit** au canal, et M1 ou M5 aide ou réoriente.
- **Repos par roulement la nuit** : au moins 2 membres éveillés à tout moment entre 01h et 09h.

## 2. Mise en place (vendredi 21h–22h30)

Objectif : que chacun puisse travailler en parallèle sans attendre les autres.

### 2.1. Dépôt Git

```
basira/
├── mobile/        # App Expo (M4)
├── backend/       # FastAPI + agents (M1, M3)
│   ├── agents/    # context, router, orchestrator, vision, money, hazard,
│   │              # place, spatial, objects, privacy, safety, language
│   ├── api/       # routes
│   ├── models/    # schémas Pydantic (le contrat d'API)
│   └── mock/      # réponses factices pour le mobile
├── glasses-sim/   # simulateur de lunettes Flask + OpenCV (M3)
├── ml/            # notebooks YOLO, dataset billets, embeddings (M2)
├── tests/         # jeux de test, scripts de latence (M5)
└── docs/          # cahier des charges, workflow, pitch
```

- Une branche par membre (m1-agents, m2-vision…), fusion vers main par pull request relue en 2 minutes par un autre membre.
- Clés API dans un fichier .env jamais commité ; un .env.example est commité.

### 2.2. Contrat d'API d'abord

M3 écrit les schémas Pydantic de /api/assistant/ask et /api/context/tick **avant toute autre chose**, puis un serveur de maquette qui renvoie des réponses factices. M4 développe l'application contre cette maquette sans attendre les vrais modèles.

### 2.3. Tests de faisabilité immédiats

| **Test** | **Qui** | **Critère** | **Si échec** |
|---|---|---|---|
| Reconnaissance vocale sur 10 phrases en derja enregistrées par l'équipe | M3 | Au moins 7 phrases sur 10 comprises | Questions en arabe/français, réponses en derja |
| Modèle vision-langage via API sur 5 photos du campus | M1 | Description correcte en moins de 4 s | Changer de fournisseur ou de modèle |
| Voix arabe de synthèse sur le téléphone | M4 | Phrase en derja compréhensible | Service de synthèse vocale cloud |
| YOLO26n sur le téléphone ou serveur | M2 | Détection en moins de 300 ms | Modèle plus petit ou résolution réduite |

### 2.4. Collecte des billets (toute l'équipe, 30 minutes)

- Billets de 5, 10, 20 et 50 DT : environ 150 à 200 photos par valeur.
- Varier : recto/verso, plié, partiellement caché, plusieurs billets ensemble, lumière forte/faible, fonds différents, mains visibles.
- Garder 20 % des photos de côté pour le jeu de test (jamais utilisées à l'entraînement).

## 3. Planning par phases

| **Phase** | **Créneau** | **Objectif** | **Jalon de fin (Definition of Done)** |
|---|---|---|---|
| 1. Fondations | Ven 22h30 → Sam 01h | Chaque brique marche seule | App qui prend une photo et parle ; API qui répond ; VLM appelé ; billets annotés |
| 2. Bout en bout v0 | Sam 01h → 04h | Premier flux complet | Question vocale → photo → description → réponse vocale sur le téléphone |
| Repos | Sam 04h → 09h | Roulement | — |
| 3. MVP P0 | Sam 09h → 13h | Le cœur du produit | Cadrage, description de lieu générique, lecture arabe/français, billets, réponses en derja |
| 4. Différenciation P1 | Sam 13h → 18h | Ce qui fait gagner | Connexion lunettes + bascule caméra, Context Agent, alertes de danger, confidentiel, heures d'horloge + son + vibrations, Mes objets, mémoire |
| **GEL** | **Sam 18h** | **Plus aucune nouvelle fonctionnalité** | — |
| 5. Stabilisation | Sam 18h → 22h | Fiabilité | Tests de généralisation passés, latence mesurée, vidéo de secours enregistrée |
| 6. Pitch | Sam 22h → Dim 02h | Convaincre | Pitch deck complet, test utilisateur si possible |
| 7. Répétitions | Dim 08h → 10h30 | Démo parfaite | 3 répétitions chronométrées sans incident |
| Dépôt | Dim 11h → 12h | Livrer | Code, pitch deck, vidéo déposés |

### 3.1. Phase 1 : Fondations (Ven 22h30 → Sam 01h)

| **Membre** | **Tâches** |
|---|---|
| M1 | Client API du modèle vision-langage ; prompt générique de description ; squelette LangGraph (routeur + orchestrateur vides) |
| M2 | Annotation des billets (Roboflow ou Label Studio) ; lancement de l'entraînement YOLO sur Colab/Kaggle ; YOLO26n général branché |
| M3 | FastAPI + schémas + maquette ; reconnaissance vocale branchée ; base SQLite créée |
| M4 | App Expo : écran unique, appui long pour parler, capture photo, envoi à la maquette, lecture vocale de la réponse |
| M5 | Préparer les jeux de test : 10 photos de lieux variés, 20 questions libres, 5 panneaux arabe/français, photos d'un distributeur ; démarrer la recherche des chiffres INS |

### 3.2. Phase 2 : Bout en bout v0 (Sam 01h → 04h)

- M4 bascule de la maquette vers le vrai backend.
- M1 + M3 branchent le pipeline minimal : reconnaissance vocale → routeur → Vision Agent → Language Agent → réponse.
- M2 vérifie les premiers résultats de l'entraînement des billets.
- M5 teste le flux complet sur le téléphone et note chaque bug dans le tableau.

**Jalon go/no-go à 04h :** si le flux complet ne marche pas, toute l'équipe se concentre dessus au réveil avant tout le reste.

### 3.3. Phase 3 : MVP P0 (Sam 09h → 13h)

| **Membre** | **Tâches** |
|---|---|
| M1 | Routeur d'intention multilingue ; Language Agent (réponses courtes en derja) ; Place Agent avec prompt générique |
| M2 | Money Agent branché ; Frame Agent (flou, luminosité, objet coupé) |
| M3 | Endpoints /api/assistant/ask, /api/money/recognize ; mesure de la latence de chaque étape |
| M4 | Consignes de cadrage vocales ; son d'attente ; gestion des erreurs réseau |
| M5 | Évaluation des billets sur le jeu de test ; tests de description sur les 10 lieux ; liste des bugs |

**Jalon go/no-go à 13h :** billets à moins de 90 % → limiter à 3 valeurs (10, 20, 50 DT). Reconnaissance de la derja trop faible → plan de secours (questions en arabe/français).

### 3.4. Phase 4 : Différenciation P1 (Sam 13h → 18h)

| **Membre** | **Tâches** |
|---|---|
| M1 | Context Agent (bascule automatique) ; Privacy Guard ; Safety Agent ; ordre de priorité des messages |
| M2 | Hazard Agent (objets au sol dans l'axe de marche) ; Spatial Agent (heures d'horloge, proximité) ; embeddings « Mes objets » |
| M3 | Simulateur de lunettes (1 h) ; endpoint /api/context/tick ; mémoire des observations ; objets personnels |
| M4 | Connexion aux lunettes (/status, /capture), délai de 3 s, bascule et reconnexion, annonces vocales ; son stéréo, vibrations, alerte prioritaire qui coupe la parole ; pause caméra en mode secret ; commandes « mode secret », « seket », « 7ki » |
| M5 | Tests de chaque comportement automatique ; préparation des accessoires de démo (sac, billets, photo de distributeur, panneau bilingue) |

**Jalon à 16h :** « Mes objets » ou la mémoire ne marche pas encore → on les coupe et on garde l'énergie pour stabiliser le reste.

### 3.5. Phases 5 à 7 : Stabilisation, pitch, répétitions

- **Sam 18h–22h :** tests de généralisation (section 7), correction des bugs, enregistrement de la vidéo de secours (démo complète filmée), atelier pitch des organisateurs.
- **Sam 22h–Dim 02h :** pitch deck (section 8), test avec une personne malvoyante si possible (même par appel vidéo), relecture du code et du README.
- **Dim 08h–10h30 :** 3 répétitions chronométrées de la démo et du pitch, dans une lumière proche de celle du jury.
- **Dim 11h–12h :** dépôt du code, du pitch deck et de la vidéo.

## 4. Workflow d'exécution de l'application

Ce qui se passe dans l'application à chaque instant. Deux boucles tournent en parallèle : une boucle de contexte automatique, et une boucle question-réponse déclenchée par la voix.

### 4.1. Diagramme

```mermaid
flowchart TD
GL["Lunettes (si connectées)"] --> SRC["Source de caméra"]
PH["Caméra téléphone (secours)"] --> SRC
SRC -- "image toutes les 1 à 2 s" --> CTX["Context Agent"]
CTX --> FR["Frame Agent : image exploitable ?"]
CTX --> SENS{"Élément sensible ?"}
CTX --> HAZ{"Danger proche ?"}
CTX --> CHG{"Nouveau lieu ?"}
SENS -- oui --> PG["Privacy Guard : caméra en pause, écouteurs"]
HAZ -- oui --> AL["Alerte prioritaire : voix + vibration + son"]
CHG -- oui --> PL["Place Agent : résumé court du lieu"]
MIC["Question vocale"] --> STT["Reconnaissance vocale"] --> RT["Intent Router"]
RT -- "commande fréquente" --> AG["Agents directs (billets, lecture, objets…)"]
RT -- "question ouverte" --> OR["Orchestrator (LLM)"] --> AG
AG --> SF["Safety Agent"]
PL --> SF
SF --> PRIO["File de priorité des messages"]
AL --> PRIO
PG --> PRIO
PRIO --> LANG["Language Agent (derja / arabe / français)"] --> OUT["Voix + son stéréo + vibration"]
```

### 4.2. Ordre de priorité des messages

| **Priorité** | **Comportement** | **Déclencheur** | **Effet** |
|---|---|---|---|
| 1 | Confidentiel | Clavier, carte, document ou écran sensible détecté, ou « mode secret » | Caméra en pause, aucun envoi, sortie audio dans les écouteurs |
| 2 | Sécurité | Obstacle proche dans l'axe de marche | Coupe toute autre phrase, vibration forte |
| 3 | Réponse à une question | Voix de l'utilisateur | Réponse courte, détails sur « zid » |
| 4 | Information spontanée | Changement de lieu | Une phrase de résumé ; désactivable avec « seket » |

## 5. Le Context Agent : bascule automatique

C'est le cœur agentique du projet : l'agent perçoit le contexte et choisit seul son comportement. Pour économiser batterie et appels API, seuls YOLO et la comparaison d'images tournent en continu ; le modèle vision-langage n'est appelé que sur changement de lieu ou sur question.

```
def context_tick(frame, state):
    if not frame_ok(frame):                       # flou, sombre
        return None                               # on ignore l'image
    dets = yolo(frame)                            # ~100-300 ms
    # 1. Confidentialité (priorité absolue)
    if state.secret_forced or is_sensitive(dets, frame):
        return Event(PRIVACY, pause_camera=True)
    # 2. Sécurité
    hazard = find_hazard(dets, zone="bas_centre", min_size=0.08)
    if hazard and not recently_announced(hazard, state):
        return Event(HAZARD, hazard, interrupt=True)
    # 3. Nouveau lieu (similarité d'embeddings)
    emb = clip_embed(frame)
    if cosine(emb, state.last_place_emb) < 0.75 and state.talkative:
        state.last_place_emb = emb
        return Event(PLACE, summary=vlm_place_summary(frame))
    # 4. Objets personnels vus -> mémoire silencieuse
    remember_personal_objects(dets, frame, state)
    return None
```

Les seuils (0,75 pour le changement de lieu, taille minimale d'un obstacle, délai avant de répéter une alerte) sont des valeurs de départ, à ajuster en Phase 5 avec les tests réels.

## 5 bis. Connexion aux lunettes et bascule de caméra

Côté mobile (M4), toute l'application lit ses images via une seule fonction getFrame(), qui cache la source réelle.

```
GLASSES_URL = "http://basira-glasses.local"   # ou IP du simulateur
async function getFrame() {
  if (source === "glasses") {
    try {
      const img = await fetchWithTimeout(GLASSES_URL + "/capture", 3000)
      return img
    } catch {
      source = "phone"
      speak("Lunettes introuvables, j'utilise le téléphone")
    }
  }
  return await phoneCamera.takePicture({ quality: 0.6 })
}
// toutes les 30 s en mode téléphone : GET /status sur les lunettes
// si OK -> source = "glasses" ; speak("Lunettes connectées")
```

Simulateur (M3), environ 25 lignes : Flask expose /capture (image JPEG de la webcam du portable via OpenCV) et /status (JSON avec batterie simulée). Le portable et le téléphone doivent être sur le même réseau Wi-Fi.

## 6. Prompts génériques

Un seul prompt de base, sans aucun lieu codé en dur. M1 le maintient dans backend/agents/prompts.py.

```
Tu es Basira, l'assistant visuel d'une personne aveugle en Tunisie.
Langue de réponse : {langue} (par défaut derja tunisienne, en arabizi
ou en arabe selon la voix de synthèse).
Règles :
1. Identifie d'abord le type de lieu.
2. Réponds dans cet ordre : dangers et sorties, puis ce qui répond
   à la question, puis les détails seulement si on te les demande.
3. Positions en heures d'horloge (12 h = devant), proximité en
   "très proche / proche / loin". Jamais de mètres, jamais
   d'instruction de déplacement chiffrée.
4. Ne décris jamais les personnes (âge, apparence, identité) :
   dis seulement "une personne" ou "une chaise occupée".
5. Si tu vois un code, une carte bancaire ou un document
   d'identité, ne lis aucun numéro et signale "information sensible".
6. Si tu n'es pas sûr, dis-le.
7. Maximum 2 phrases courtes.
Objets détectés (YOLO + positions) : {detections_json}
Question de l'utilisateur : {question}
```

## 7. Tests

### 7.1. Tests par phase

| **Phase** | **Ce que M5 vérifie** |
|---|---|
| 1 | Chaque brique répond isolément ; contrat d'API respecté |
| 2 | Le flux complet marche sur le téléphone, en Wi-Fi et en 4G |
| 3 | Billets ≥ 95 % (ou ≥ 90 % sur 3 valeurs) ; 5 panneaux bilingues lus ; cadrage déclenché sur photos floues |
| 4 | Simulateur coupé → bascule sur le téléphone en moins de 3 s, puis retour automatique ; sac posé au sol → alerte en moins d'1 s ; clavier de distributeur → caméra en pause ; nouveau lieu → résumé spontané ; sac personnel reconnu parmi 3 sacs |
| 5 | Tests de généralisation et de latence ci-dessous |

### 7.2. Test de généralisation (Sam 18h)

C'est la preuve que l'assistant n'est pas limité aux exemples. À faire par des personnes **qui n'ont pas vu la préparation** (autres équipes, bénévoles, mentors) :

- **5 lieux non préparés** du campus : couloir, cafétéria, escalier, bureau, extérieur.
- **20 questions libres** posées par ces personnes, en derja ou en français.
- Chaque réponse est notée : utile / partiellement utile / fausse. Objectif : au moins 15 sur 20 utiles et aucune fausse sur un danger.

### 7.3. Mesure de la latence

| **Type de requête** | **Objectif** |
|---|---|
| Alerte de danger | < 1 s |
| Consigne de cadrage | < 0,5 s |
| Billets, objets personnels | < 2 s |
| Lecture, description | < 4 s |
| Question ouverte | < 6 s |

M3 journalise le temps de chaque étape (reconnaissance vocale, YOLO, VLM, synthèse) pour savoir où optimiser.

## 8. Workflow du pitch

### 8.1. Structure du pitch deck (environ 10 slides)

- **Accroche :** une histoire vraie de 20 secondes (quelqu'un qui doit donner son code de carte, ou qui trébuche sur un objet).
- **Le problème :** chiffres INS du handicap visuel en Tunisie.
- **Les trois promesses :** « Ne plus tomber. Ne plus attendre quelqu'un. Ne plus donner son code. »
- **La solution :** les lunettes Basira, et le téléphone en secours et pour l'accès universel.
- **Démo en direct** (ou vidéo de secours).
- **L'IA :** architecture agentique, Context Agent, few-shot « Mes objets », modèle billets TND.
- **Pourquoi nous :** tableau comparatif avec Seeing AI / Be My AI / Lookout.
- **Impact et indicateurs.**
- **Déploiement et modèle économique :** gratuit pour les utilisateurs, licences B2G/B2B, partenaire associatif.
- **L'équipe et la suite.**

### 8.2. Qui fait quoi

- M5 construit le deck ; tous relisent leur partie technique.
- Deux présentateurs : un pour le récit et l'impact, un pour la démo et la technique.
- Une personne dédiée au téléphone pendant la démo, une autre prête à lancer la vidéo de secours.

## 9. Points de décision (go/no-go)

| **Moment** | **Question** | **Si non** |
|---|---|---|
| Ven 22h30 | La reconnaissance vocale comprend-elle la derja ? | Questions en arabe/français, réponses en derja |
| Sam 04h | Le flux complet marche-t-il sur le téléphone ? | Toute l'équipe dessus au réveil |
| Sam 13h | Billets ≥ 90 % ? | Réduire à 3 valeurs |
| Sam 16h | « Mes objets » et la mémoire marchent-ils ? | Les couper, stabiliser le reste |
| Sam 18h | Gel des fonctionnalités | Non négociable |
| Sam 22h | La vidéo de secours est-elle enregistrée ? | Priorité absolue avant le pitch |

## 10. Check-list du jour J

- Téléphone chargé + batterie externe + câble.
- Écouteurs (pour montrer le mode confidentiel).
- Portable avec le simulateur de lunettes prêt, sur le même Wi-Fi que le téléphone ; support de poitrine pour le téléphone.
- Partage de connexion 4G prêt en secours du Wi-Fi.
- Backend lancé et testé 30 minutes avant ; URL vérifiée dans l'app.
- Accessoires : sac personnel enregistré, billets de 10 et 20 DT, photo de distributeur, panneau bilingue, objet à poser au sol.
- Moyen de projeter l'écran du téléphone et de faire entendre le son.
- Vidéo de secours sur deux appareils différents.
- Pitch deck en PDF sur une clé USB et en ligne.
- Transport vers la Tour EY organisé (covoiturage).
