# CAHIER DES CHARGES

# BASIRA (بصيرة)

**See beyond sight – voir au-delà du regard**

**Assistant vocal intelligent de perception de l'environnement pour les personnes aveugles et malvoyantes, pensé pour la Tunisie. Trois promesses : sécurité, autonomie, confidentialité.**

**Version :** 4.0

**Événement :** Hackathon Dauphine 2026 – AI for Inclusion

**Équipe :** Équipe 10 (5 membres)

**Durée de développement effective :** environ 40 heures (vendredi 18h → dimanche 11h, dépôt de 11h à 12h)

**Plateforme cible :** lunettes connectées avec caméra (produit visé) + application Android (centre de traitement et mode de secours)

**Technologies principales :** Agentic AI, Computer Vision, modèles vision-langage, few-shot learning, reconnaissance et synthèse vocale multilingues (derja, arabe, français)

## 1. Présentation générale du projet

### 1.1. Contexte

Les personnes aveugles et malvoyantes rencontrent quotidiennement des difficultés pour comprendre leur environnement : identifier les objets et leur position, lire les panneaux, reconnaître les espaces, manipuler de l'argent, retrouver leurs affaires.

En Tunisie, selon le recensement 2024 de l'INS, **15,5 % de la population** vit avec un handicap. Le recensement adopte les standards du Washington Group, ce qui permet d'isoler les personnes ayant une difficulté visuelle.

**À compléter avant le pitch :** relever dans le bulletin « Handicap » de l'INS (septembre 2025) le nombre et la part des personnes déclarant une difficulté visuelle, et l'utiliser comme chiffre d'ouverture.

Des applications d'assistance visuelle existent (Seeing AI, Be My Eyes / Be My AI, Google Lookout, Envision), mais elles ne répondent pas aux réalités tunisiennes : elles ne comprennent pas et ne parlent pas le dialecte tunisien, ne reconnaissent pas de façon fiable les billets en dinars, lisent mal la signalétique bilingue arabe/français et dépendent fortement d'une connexion Internet.

### 1.2. Problématique

Comment concevoir un assistant intelligent qui permette à une personne aveugle ou malvoyante en Tunisie de comprendre son environnement, de gérer son argent et de retrouver ses objets personnels, à travers une interaction vocale naturelle **dans sa propre langue**, avec des réponses rapides et des incertitudes signalées honnêtement ?

### 1.3. Positionnement face aux solutions existantes

| **Fonctionnalité** | **Seeing AI / Be My AI / Lookout** | **Basira** |
|---|---|---|
| Interaction en dialecte tunisien (derja) | Non | Oui (questions et réponses vocales) |
| Reconnaissance des billets en dinars (TND) | Non ou peu fiable | Oui, modèle entraîné sur les billets tunisiens |
| Lecture de panneaux bilingues arabe/français | Partielle | Oui, avec lecture dans la langue de l'utilisateur |
| Reconnaissance des objets personnels (« mon sac », « mes clés ») | Non | Oui, apprentissage en quelques photos |
| Directions en heures d'horloge, son stéréo et vibrations | Non | Oui |
| Guidage vocal au cadrage de la photo | Partiel | Oui |
| Fonctionnement partiel hors ligne | Limité | Oui (obstacles et billets sur le téléphone, en évolution) |

### 1.4. Solution proposée

**Basira (بصيرة)** est un assistant de perception conçu pour des **lunettes connectées** équipées d'une caméra, reliées à l'application Android de l'utilisateur. Si les lunettes ne sont pas disponibles ou ne se connectent pas, l'application bascule automatiquement sur la caméra du téléphone : le service n'est jamais interrompu, et toute personne équipée d'un smartphone peut l'utiliser.

Le système repose sur une architecture agentique qui sélectionne automatiquement les outils d'IA adaptés à chaque situation. L'utilisateur peut :

- poser ses questions à la voix, en derja, en arabe ou en français, et recevoir la réponse dans la même langue ;
- être guidé à la voix pour bien cadrer la photo (« lève un peu le téléphone ») ;
- obtenir une description de son environnement ;
- connaître la position des objets en **heures d'horloge** (« une chaise à 10 heures, proche »), avec un son stéréo placé du bon côté et une vibration selon la proximité ;
- lire les panneaux, numéros de salles et étiquettes, en arabe comme en français ;
- reconnaître et compter les billets en dinars tunisiens ;
- apprendre à l'application ses **objets personnels** en quelques photos, puis les retrouver ;
- interroger la mémoire de ses observations passées (« où était mon sac ? ») ;
- comprendre un lieu inconnu : forme d'une salle, position du formateur, chaises libres, équipements des toilettes ;
- être alerté des dangers : obstacle ou objet tombé au sol, marche, porte entrouverte ;
- effectuer seul ses opérations sensibles (retrait au distributeur, lecture d'un courrier privé) grâce au mode confidentiel.

### 1.5. Proposition de valeur

**« Il suffit de porter ses lunettes, ou de prendre son téléphone : l'IA lui dit où il est, ce qui l'entoure et comment s'y débrouiller, seul et en sécurité. »**

**« Seeing AI ne parle pas tunisien et ne reconnaît pas un billet de 10 dinars. Basira, si. »** Un assistant visuel qui parle la langue de l'utilisateur, connaît son environnement local et reconnaît ses propres objets.

**Le nom :** en arabe, « basîr » (بصير) est la manière traditionnelle et respectueuse de désigner une personne aveugle, et « basîra » (بصيرة) désigne la vue intérieure, la clairvoyance. Basira, c'est voir au-delà du regard.

### 1.6. Trois utilités clés : sécurité, autonomie, confidentialité

Basira est un **assistant généraliste** : il fonctionne dans n'importe quel lieu (maison, rue, université, administration, magasin, hôpital, transports, lieu de travail…) et répond à n'importe quelle question de l'utilisateur sur son environnement. Il ne repose pas sur une liste de scénarios prédéfinis : le modèle vision-langage et les agents s'adaptent à ce que la caméra voit et à ce que la personne demande.

Toute sa valeur se résume en trois utilités. Les situations citées ci-dessous sont **des exemples illustratifs**, pas une limite du périmètre.

#### A. Sécurité physique : éviter les chutes et les accidents (exemples)

- **À la maison :** une boîte tombée par terre, un sac laissé au milieu du couloir, une chaise déplacée. L'application signale l'obstacle avant que la personne ne trébuche : « Attention, objet par terre à 12 heures, très proche. »
- **Dans une salle :** chaises, tables, cartables posés au sol, marche d'estrade.
- **Dans un lieu public :** marches, porte entrouverte, objet au sol sur le passage.
- Signalement par la voix, une vibration forte et un son placé du côté du danger.

#### B. Autonomie : se débrouiller sans accompagnant, partout (exemples)

- **Salle de formation ou amphithéâtre :** forme de la salle, rangées, chaises libres, position du formateur, du tableau et de la porte : « La salle est rectangulaire. Le formateur est à 12 heures, au fond, devant le tableau. Une chaise libre à 2 heures, proche. »
- **Toilettes :** lecture du panneau Hommes/Femmes (arabe/français), puis position du lavabo, du savon, du sèche-mains, du distributeur de papier et de la poubelle, sans avoir à demander de l'aide.
- **Lieux publics et administrations :** lire les panneaux, trouver un guichet, un numéro de bureau, une sortie.
- **Vie quotidienne :** payer et vérifier sa monnaie, lire une étiquette, retrouver ses objets personnels.

#### C. Confidentialité : ses données restent les siennes (exemples)

- **Retrait au distributeur :** aujourd'hui, beaucoup de personnes aveugles doivent donner leur code de carte à un accompagnant. Avec Basira, l'application lit l'écran du distributeur (messages, montants, boutons), puis passe en **mode confidentiel** pendant la saisie du code : la caméra est mise en pause, aucune image n'est envoyée ni conservée, et le guidage se fait dans les écouteurs. Le code n'est jamais vu par personne, ni par l'application.
- **Courriers et documents privés :** relevé bancaire, résultat d'analyse, courrier administratif lus sans les confier à un tiers.
- **Argent :** compter et vérifier sa monnaie sans dépendre de l'honnêteté d'un inconnu.

#### Avant / après Basira (quelques exemples)

| **Situation** | **Aujourd'hui** | **Avec Basira** |
|---|---|---|
| Objet tombé au sol à la maison | Risque de chute | Alerte vocale + vibration avant l'obstacle |
| Entrer dans une salle de formation | Attendre qu'on le guide jusqu'à une chaise | Connaît la forme de la salle, la chaise libre et la position du formateur |
| Aller aux toilettes dans un lieu inconnu | Besoin d'un accompagnant | Trouve et utilise seul les équipements |
| Retirer de l'argent | Donne son code de carte à un accompagnant | Fait l'opération seul, code jamais partagé |
| Lire un courrier privé | Le confie à un proche ou à un inconnu | Le lit seul, dans ses écouteurs |

### 1.7. Pourquoi des lunettes, et pourquoi un mode téléphone

| **Lunettes connectées (cible)** | **Caméra du téléphone (secours et accès universel)** |
|---|---|
| Mains libres : la canne reste dans une main, l'autre est disponible | Aucun matériel supplémentaire : fonctionne sur tout smartphone Android |
| La caméra regarde là où la tête est tournée : plus de problème de cadrage | Gratuit pour l'utilisateur : accessible dès aujourd'hui, y compris aux personnes à faibles revenus |
| Analyse continue naturelle : alertes de danger et changement de lieu sans rien tenir | Prend le relais automatiquement si les lunettes sont déchargées, perdues ou déconnectées |
| Directions en heures d'horloge alignées sur le visage | Même pipeline d'IA, mêmes fonctionnalités |

Ce double fonctionnement répond aussi à la question du coût : **l'application est utilisable par tous avec un simple téléphone**, et les lunettes sont l'option confort, financée par des associations, des programmes d'inclusion ou les employeurs.

**État du prototype :** le module de connexion aux lunettes est développé et testé avec un simulateur de lunettes (section 3.0). Le prototype ne dispose pas de lunettes physiques ; en démonstration, l'application constate l'absence de lunettes et bascule sur la caméra du téléphone.

## 2. Objectifs du projet

### 2.1. Objectif général

Développer un assistant mobile qui transforme les informations visuelles en informations spatiales et vocales accessibles, adaptées au contexte tunisien, pour renforcer l'autonomie des personnes aveugles et malvoyantes.

### 2.2. Objectifs spécifiques

- Se connecter à des lunettes caméra et basculer automatiquement sur la caméra du téléphone en cas d'échec.
- Offrir une interaction vocale naturelle en derja, en arabe et en français.
- Guider l'utilisateur pour cadrer correctement la caméra.
- Décrire une scène et répondre à des questions sur celle-ci.
- Lire le texte de l'environnement, en arabe et en français.
- Reconnaître les billets en dinars tunisiens.
- Communiquer les positions en heures d'horloge, avec retour audio stéréo et vibrations.
- Permettre l'apprentissage d'objets personnels en quelques photos (few-shot).
- Conserver et interroger une mémoire des observations.
- Orchestrer ces capacités par une architecture agentique rapide (routeur d'intention et orchestrateur).
- Garantir des réponses fondées sur les sorties des modèles, avec signalement des incertitudes.
- Décrire la disposition d'un lieu (salle, toilettes, guichet) pour permettre de s'y débrouiller sans accompagnant.
- Alerter des dangers au sol et sur le passage pour prévenir les chutes.
- Protéger les opérations sensibles (code de carte, documents privés) grâce à un mode confidentiel.

## 3. Périmètre fonctionnel et priorités

Chaque module est classé par priorité pour tenir dans les 40 heures disponibles. On ne commence une priorité que lorsque la précédente fonctionne de bout en bout.

| **Priorité** | **Signification** | **Modules** |
|---|---|---|
| **P0** | Indispensable : la démo n'existe pas sans | Interaction vocale multilingue, guidage au cadrage, description de scène et Mode Lieu, lecture de texte, reconnaissance des billets |
| **P1** | Différenciant : ce qui fait gagner | Connexion lunettes + bascule automatique, Mode Sécurité (alertes de danger), mode confidentiel, heures d'horloge + son stéréo + vibrations, objets personnels, mémoire |
| **P2** | Bonus, seulement si le temps le permet | Profondeur détaillée, mode hors ligne, préférences avancées |

### 3.0. Module de connexion aux lunettes et bascule de caméra (P1)

Toute l'IA travaille sur une **source de caméra interchangeable** : le reste du système ne sait pas si l'image vient des lunettes ou du téléphone.

#### Fonctionnement

- **Au lancement :** l'application recherche les lunettes sur le réseau Wi-Fi local (adresse enregistrée ou découverte mDNS « basira-glasses.local »).
- **Connexion réussie :** les images sont récupérées depuis les lunettes (une image par seconde, plus si besoin) ; annonce « Lunettes connectées ».
- **Échec ou coupure :** si aucune image n'arrive pendant 3 secondes, l'application bascule sur la caméra du téléphone et annonce « Lunettes introuvables, j'utilise le téléphone ».
- **Reconnexion :** une nouvelle tentative toutes les 30 secondes ; retour automatique aux lunettes, avec annonce.
- **État visible :** indicateur à l'écran et son distinct pour chaque changement de source.

#### Protocole retenu pour les lunettes

- Lunettes avec module caméra Wi-Fi (type ESP32-CAM ou équivalent) exposant un point d'accès HTTP : GET /capture renvoie une image JPEG, GET /status renvoie l'état (batterie, résolution).
- Protocole simple, standard et peu coûteux, compatible avec des montures bon marché.
- Évolution : appairage Bluetooth Low Energy pour la découverte, et diffusion vidéo continue.

#### Simulateur de lunettes

Pour tester et démontrer la connexion sans matériel, un script Python (Flask + OpenCV) sur un ordinateur portable expose exactement la même interface (/capture, /status) à partir de sa webcam. On peut l'arrêter à tout moment pour simuler une coupure.

**Vie privée renforcée avec des lunettes :** voyant lumineux indiquant aux personnes autour que la caméra est active, pause automatique en situation sensible (distributeur, toilettes), aucune image stockée.

### 3.1. Module d'interaction vocale multilingue (P0)

C'est l'interface principale. L'écran ne sert que de support : tout doit pouvoir se faire à la voix et avec un seul grand bouton.

#### Fonctionnalités

- Appui long sur toute la surface de l'écran pour parler, relâcher pour envoyer.
- Reconnaissance vocale de la derja, de l'arabe et du français, y compris quand ils sont mélangés.
- Réponse vocale dans la langue de la question (derja par défaut).
- Commandes courtes : « décris », « a9ra » (lis), « chhal men flous » (combien d'argent), « win … » (où est…), « 3awed » (répète).
- Vitesse de la voix réglable.

#### Technologies

- Reconnaissance vocale : Whisper (large-v3 ou turbo) via API, ou un modèle open source spécialisé en dialecte tunisien s'il donne de meilleurs résultats aux tests de la première soirée.
- Synthèse vocale : voix arabe de la synthèse vocale Android, ou service cloud si la qualité en derja est insuffisante.
- Les réponses en derja sont rédigées par le LLM en arabe tunisien, puis lues par la voix arabe.

**Plan de secours :** si la reconnaissance de la derja est trop faible, l'utilisateur peut parler en arabe ou en français, et la réponse reste en derja. Le pitch présente la derja comme un axe de développement, en montrant ce qui marche déjà.

### 3.2. Module de guidage au cadrage (P0)

Indispensable en mode téléphone, car une personne aveugle ne sait pas où elle vise. Avec les lunettes, la caméra suit la tête et ce module sert surtout à détecter une image floue ou sombre. Avant toute analyse, l'application vérifie la qualité de l'image et guide l'utilisateur.

- Détection d'image floue (variance du Laplacien, OpenCV) : « Ne bouge pas, je reprends. »
- Détection d'image trop sombre ou surexposée : « C'est trop sombre, approche-toi d'une lumière. »
- Texte ou objet coupé au bord de l'image (position des boîtes englobantes) : « Le panneau est coupé en haut, lève un peu le téléphone. »
- Mode « recherche » : bip de plus en plus rapide quand l'objet recherché se rapproche du centre de l'image.

### 3.3. Module de perception visuelle (P0)

#### Fonctionnalités

- Capture d'images depuis la caméra (photo unique ou rafale de 2 à 3 images pour fiabiliser).
- Détection d'objets.
- Description générale de la scène et réponse aux questions.
- Production d'une représentation structurée : objets, coordonnées, scores de confiance.

#### Technologies

- YOLO26n : détection d'objets rapide.
- Qwen3-VL via API (ou modèle vision-langage équivalent) : description, questions, lecture de texte.
- Images redimensionnées (côté le plus long : 1024 px) avant envoi pour réduire la latence.

### 3.4. Module de lecture de texte (P0)

- Lecture des panneaux, numéros de salles, étiquettes, documents courts.
- Prise en charge de l'arabe et du français, y compris sur un même panneau bilingue.
- Lecture prioritaire dans la langue de l'utilisateur, l'autre langue étant proposée ensuite.
- Lecture assurée par le modèle vision-langage ; PaddleOCR reste en secours, ou pour du texte latin très dense.

### 3.5. Module de reconnaissance des billets en dinars (P0)

Fonction quotidienne essentielle, absente des solutions internationales, et moment fort de la démonstration.

- Reconnaissance des billets en circulation (5, 10, 20 et 50 dinars, anciennes et nouvelles séries si possible).
- Plusieurs billets à la fois : « 3andek 20 dinar w 10 dinar, el majmou3 30 dinar. »
- Annonce d'incertitude si le billet est plié ou partiellement visible : « Je ne suis pas sûr, retourne le billet. »
- Pièces de monnaie : perspective (difficulté visuelle plus forte).

#### Données et modèle

- Jeu de données constitué par l'équipe : environ 150 à 200 photos par valeur faciale (recto, verso, plié, différents éclairages et fonds).
- Fine-tuning de YOLO26n (1 à 2 heures d'entraînement sur GPU, par exemple Colab ou Kaggle).
- Objectif : au moins 95 % de bonnes reconnaissances sur un jeu de test séparé.

### 3.6. Mode Lieu : comprendre un espace (P0)

Répond à la question « Où suis-je et comment c'est organisé ? », **pour n'importe quel lieu**. Le type de lieu est reconnu automatiquement, puis la description est structurée selon ce qui est utile à la personne. Utilité : **autonomie**.

#### Fonctionnalités

- Commande : « Wasfli el blasa » (décris-moi l'endroit). L'utilisateur balaie lentement la pièce ; l'application assemble 3 à 5 images.
- Exemples de lieux (liste non limitative) :
- **Salle de formation :** forme de la salle, nombre approximatif de rangées, chaises libres, position du formateur, du tableau, de la porte et de la sortie.
- **Toilettes :** lecture du panneau Hommes/Femmes, position du lavabo, du savon, du sèche-mains, du papier, de la poubelle et de la porte de la cabine.
- **Guichet ou administration :** guichets, numéros, file d'attente, ticket d'appel.
- **Et tout autre lieu :** cuisine, chambre d'hôtel, magasin, pharmacie, café, quai de métro ou station de louage, cabinet médical, bureau…
- Réponse structurée du plus important au détail, en heures d'horloge : d'abord la sortie et les dangers, puis le reste sur demande (« zid »).

#### Technologies

- Modèle vision-langage avec un prompt générique : identifier le type de lieu, puis décrire dans l'ordre sorties et dangers, éléments utiles à la demande de l'utilisateur, puis détails. Aucun lieu n'est codé en dur.
- YOLO26n et Spatial Agent pour positionner les éléments.

**Respect de la vie privée dans les toilettes et les salles :** les personnes présentes ne sont ni décrites ni identifiées (on dit seulement « une chaise occupée »), aucune image n'est conservée, et dans les toilettes l'analyse est limitée aux équipements.

### 3.7. Module d'intelligence spatiale (P1)

#### Fonctionnalités

- Position horizontale convertie en **heures d'horloge** (de 9 heures à 3 heures), système utilisé dans l'apprentissage des déplacements des personnes aveugles.
- Proximité relative : « très proche », « proche », « loin ».
- **Son stéréo** : un bip est joué plus fort dans l'oreille gauche ou droite selon la position de l'objet.
- **Vibration** dont l'intensité augmente avec la proximité de l'objet.
- Comparaison de proximité entre objets (« la porte est plus loin que la chaise »).

#### Technologies

- Géométrie des boîtes englobantes (OpenCV, NumPy) pour la direction.
- Proximité estimée d'abord par la taille relative de la boîte englobante ; Depth Anything V2 Small appelé uniquement quand la question porte sur la distance.
- Haptique et audio stéréo côté mobile.

#### Exemple de réponse

« Fama korsi 3la sa3a 10, 9rib barcha. El beb 9oddemek, b3id chwaya. » (Une chaise à 10 heures, très proche. La porte en face, un peu plus loin.)

**Règle de sécurité :** les estimations de profondeur monoculaire ne sont jamais présentées comme des distances en mètres. L'application **signale** les dangers (Mode Sécurité) mais ne donne pas d'instruction de déplacement chiffrée (« avance de 3 pas ») et ne remplace ni la canne blanche ni un chien-guide.

### 3.8. Mode Sécurité : alertes de danger (P1)

Répond à la question « Est-ce que je risque de tomber ou de me blesser ? », dans n'importe quel environnement, intérieur ou extérieur. Utilité : **sécurité physique**.

#### Fonctionnalités

- **Vérification du passage :** commande « Fama 7aja 9oddemi ? » (il y a quelque chose devant moi ?) ou mode continu lent (une analyse toutes les 1 à 2 secondes, téléphone tenu à hauteur de poitrine).
- **Obstacles au sol :** sac, boîte, chaussures, câble, objet tombé, détectés dans la moitié basse de l'image et dans l'axe de marche (de 11 heures à 1 heure).
- **Dangers d'environnement :** marches, escalier, trou, trottoir abîmé, porte entrouverte, sol mouillé, chaise ou table sur le passage, et tout autre élément jugé dangereux par le modèle vision-langage (liste non fermée).
- **« Quelque chose a changé » à la maison :** comparaison avec la dernière observation mémorisée d'une pièce pour signaler un objet qui n'était pas là avant.
- **Alerte prioritaire :** l'alerte coupe toute autre réponse vocale, avec vibration forte et son placé du côté du danger.

#### Technologies

- YOLO26n (classes d'objets courants au sol) et modèle vision-langage pour les dangers non couverts par YOLO.
- Depth Anything V2 Small pour juger de la proximité dans l'axe de marche.
- Mémoire des observations pour la détection de changement à la maison.

**Limite assumée :** le Mode Sécurité est une aide supplémentaire. Une absence d'alerte ne garantit pas l'absence de danger ; la canne blanche reste indispensable. Ce message est rappelé à la première utilisation.

### 3.9. Module « Mes objets » : objets personnels (P1)

YOLO reconnaît « un sac », mais pas « mon sac ». Ce module permet à l'utilisateur d'apprendre à l'application ses propres objets.

#### Fonctionnalités

- **Enregistrement :** « 3allem sakchi » (apprends mon sac). L'application guide la prise de 3 à 5 photos sous différents angles.
- **Reconnaissance :** à chaque analyse, les objets détectés sont comparés aux objets enregistrés.
- **Recherche :** « win sakchi ? » (où est mon sac ?) : recherche dans l'image actuelle, puis dans la mémoire.
- Objets types de la démo : sac à dos, trousseau de clés, boîte de médicament, carte d'étudiant.

#### Technologies

- Embeddings visuels CLIP ou DINOv2 calculés sur les zones détectées par YOLO.
- Similarité cosinus avec les embeddings enregistrés ; seuil de confiance calibré pendant les tests.
- Stockage des vecteurs dans SQLite (blob) avec recherche NumPy au stade du prototype.

### 3.10. Module de mémoire des observations (P1)

- Enregistrement automatique des objets personnels reconnus, avec leur position relative et l'heure.
- Enregistrement manuel sur demande (« 2ayed » : mémorise).
- Recherche en langage naturel : « win chefet mfeteh ekher marra ? » (où ai-je vu mes clés la dernière fois ?).
- Réponse datée et prudente : « Tes clés étaient à droite du bureau, il y a 20 minutes. Elles ont peut-être bougé depuis. »

#### Technologies

- SQLite pour le prototype.
- PostgreSQL et pgvector comme évolution.

### 3.11. Mode confidentiel : distributeur et documents privés (P1)

Répond à la question « Puis-je le faire seul, sans révéler mes informations ? », pour **toute information sensible** : codes, cartes, documents, écrans. Le distributeur est l'exemple le plus parlant, pas le seul cas. Utilité : **confidentialité des données**.

#### Fonctionnalités

- **Activation automatique** quand l'application reconnaît une situation sensible (distributeur, terminal de paiement, clavier à code, carte bancaire, pièce d'identité, écran de téléphone ou d'ordinateur, document personnel…), ou à la voix (« mode secret »).
- **Retrait au distributeur, étape par étape :** lecture de l'écran (langue, choix du montant, confirmation, messages d'erreur), puis rappel de la disposition du clavier (touche 5 au centre avec un repère en relief).
- **Saisie du code :** la caméra (lunettes ou téléphone) est mise en pause, aucune image n'est capturée, envoyée ni enregistrée. Reprise uniquement quand l'utilisateur dit « kamelt » (j'ai fini).
- **Réponses dans les écouteurs uniquement :** si aucun écouteur n'est connecté, l'application le demande avant de lire une information sensible (montant, solde, contenu d'un courrier).
- **Documents privés :** lecture d'un relevé, d'un courrier ou d'une ordonnance sans conservation du texte ni de l'image.

#### Règles de conception

- Aucun code, solde ou numéro de carte n'est jamais stocké ni journalisé.
- Les numéros de carte détectés dans une image sont masqués avant tout envoi à un service externe.
- Indicateur sonore distinct à l'entrée et à la sortie du mode confidentiel.

### 3.12. Mode hors ligne dégradé (P2)

- YOLO exporté en TFLite et exécuté sur le téléphone pour la reconnaissance des billets et la détection d'obstacles proches.
- Annonce vocale du passage en mode hors ligne et des fonctions disponibles.
- Argument de pitch : utilisable dans les zones où la couverture réseau est faible.

### 3.13. Profil utilisateur (P2)

Pour le prototype : un profil de démonstration préconfiguré, sans authentification. Préférences stockées : langue préférée, vitesse de la voix, activation des vibrations et du son stéréo.

## 4. Architecture agentique

### 4.1. Principe général

L'architecture agentique coordonne les modules d'IA. Pour respecter l'exigence de rapidité, elle fonctionne en deux niveaux :

- **Routeur d'intention (rapide) :** reconnaît les commandes fréquentes (décrire, lire, billets, où est mon objet) par mots-clés multilingues et petit classifieur, et appelle directement les bons outils sans passer par le LLM.
- **Orchestrateur (LLM) :** prend en charge les questions ouvertes ou complexes, choisit les agents par tool calling et peut relancer une analyse.

Les modèles ne sont jamais tous exécutés systématiquement : chaque requête n'appelle que les outils nécessaires.

### 4.2. Les agents du système

| **Agent** | **Rôle** | **Outils** |
|---|---|---|
| **Intent Router** | Classe la demande en moins de 300 ms et court-circuite le LLM pour les commandes fréquentes | Mots-clés derja/arabe/français, petit classifieur |
| **Orchestrator** | Comprend les questions ouvertes, sélectionne les agents, consolide les résultats, relance si nécessaire | LangGraph, LLM avec tool calling |
| **Language Agent** | Détecte la langue, rédige la réponse finale courte en derja, arabe ou français | LLM, synthèse vocale |
| **Frame Agent** | Vérifie la qualité de l'image et produit les consignes de cadrage | OpenCV (netteté, luminosité), boîtes englobantes |
| **Vision Agent** | Détection d'objets, description de scène, lecture de texte | YOLO26n, Qwen3-VL, PaddleOCR (secours) |
| **Money Agent** | Reconnaissance et addition des billets en dinars | YOLO26n fine-tuné TND |
| **Spatial Agent** | Directions en heures d'horloge, proximité, paramètres son stéréo et vibration | OpenCV, NumPy, Depth Anything V2 (à la demande) |
| **Personal Objects & Memory Agent** | Enregistrement et reconnaissance des objets personnels, mémoire des observations | CLIP/DINOv2, SQLite |
| **Hazard Agent** | Détecte obstacles au sol, marches et changements dans une pièce ; déclenche les alertes prioritaires | YOLO26n, Depth Anything V2, mémoire |
| **Place Agent** | Décrit la disposition d'un lieu (salle, toilettes, guichet) de façon structurée | Qwen3-VL (prompts par type de lieu), Spatial Agent |
| **Privacy Guard** | Active le mode confidentiel, coupe la caméra pendant la saisie du code, masque les données sensibles, impose les écouteurs | Détection distributeur/clavier/document, règles Python |
| **Safety Agent** | Vérifie confiance et cohérence, signale les incertitudes, bloque les instructions de déplacement non fiables | Règles Python, seuils, Pydantic |

### 4.3. Diagramme de l'architecture agentique

```mermaid
flowchart TD
GL["Lunettes caméra"] -- "si connectées" --> B["Application mobile"]
PH["Caméra du téléphone"] -- "secours" --> B
A["Utilisateur (voix)"] --> B
B --> C["FastAPI Backend"]
C --> FR["Frame Agent (qualité image)"]
FR -- "image à reprendre" --> B
FR --> R["Intent Router"]
R -- "commande fréquente" --> T["Appel direct des agents"]
R -- "question ouverte" --> D["Orchestrator (LLM)"]
D --> T
T --> E["Vision Agent"]
T --> MO["Money Agent"]
T --> F["Spatial Agent"]
T --> G["Personal Objects & Memory Agent"]
T --> HZ["Hazard Agent"]
T --> PL["Place Agent"]
FR --> PG["Privacy Guard"]
PG -- "mode confidentiel : caméra en pause" --> B
E --> S["Safety Agent"]
MO --> S
F --> S
G --> S
HZ -- "alerte prioritaire" --> S
PL --> S
S --> L["Language Agent (derja / arabe / français)"]
L --> B
B --> V["Voix + son stéréo + vibration"]
```

### 4.4. Exemples de fonctionnement

#### Exemple 1 : commande fréquente (sans LLM d'orchestration)

Demande : « Chhal 3andi flous ? » (Combien d'argent j'ai ?)

- Le Frame Agent valide la netteté de l'image.
- L'Intent Router reconnaît une intention « argent ».
- Le Money Agent détecte un billet de 20 DT (confiance 0,97) et un billet de 10 DT (0,93).
- Le Safety Agent valide les scores.
- Le Language Agent répond : « 3andek 30 dinar : 20 w 10. »

#### Exemple 2 : question ouverte (avec orchestrateur)

Demande : « Fama blasa fergha bech nag3ed ? » (Y a-t-il une place libre pour m'asseoir ?)

- L'Intent Router transmet à l'Orchestrator (question ouverte).
- L'Orchestrator appelle le Vision Agent (chaises, personnes) puis le Spatial Agent (positions).
- Le Vision Agent identifie deux chaises, dont une occupée.
- Le Spatial Agent place la chaise libre à 2 heures, proche.
- Le Safety Agent ajoute une incertitude si la confiance est faible.
- Réponse : « Fama korsi fergha 3la sa3a 2, 9rib. » + bip à droite + vibration moyenne.

## 5. Architecture technique

### 5.1. Pile technologique

| **Couche** | **Technologies** |
|---|---|
| Lunettes | Module caméra Wi-Fi (type ESP32-CAM) : /capture, /status ; simulateur Python (Flask + OpenCV) pour le prototype |
| Mobile | React Native, Expo, source de caméra interchangeable (lunettes / téléphone), Expo Camera, synthèse vocale Android, Expo Haptics (vibrations), lecture audio stéréo, compatibilité TalkBack |
| Backend | Python, FastAPI, LangGraph, Pydantic, OpenCV, NumPy |
| Vision | YOLO26n (général + fine-tuné billets TND), Qwen3-VL via API, Depth Anything V2 Small (à la demande), PaddleOCR (secours) |
| Objets personnels | CLIP ou DINOv2 (embeddings), similarité cosinus |
| Voix | Whisper ou modèle spécialisé derja (reconnaissance), voix arabe (synthèse) |
| Stockage | SQLite (prototype), PostgreSQL + pgvector (évolution) |
| Hors ligne (P2) | YOLO exporté en TFLite sur le téléphone |

### 5.2. Budget de latence

Pour une personne aveugle, une réponse lente rend l'application inutilisable. Objectifs à mesurer pendant les tests :

| **Type de requête** | **Objectif** | **Moyens** |
|---|---|---|
| Alerte de danger (Mode Sécurité) | < 1 s | YOLO uniquement, alerte prioritaire |
| Consigne de cadrage | < 0,5 s | OpenCV uniquement |
| Billets, objets personnels | < 2 s | Routeur d'intention, YOLO, pas de LLM d'orchestration |
| Lecture de texte, description | < 4 s | Image réduite à 1024 px, un seul appel au modèle vision-langage |
| Question ouverte | < 6 s | Orchestrateur, profondeur uniquement si nécessaire |

Pendant le traitement, un son discret indique que l'application travaille, pour que l'utilisateur ne reste jamais dans le silence.

### 5.3. Diagramme technique

```mermaid
flowchart TD
subgraph MOBILE["Application mobile"]
  GL["Lunettes caméra (Wi-Fi)"]
  A["Caméra du téléphone (secours)"]
  CS["Source de caméra + bascule auto"]
  B["Micro"]
  C["Interface (un grand bouton)"]
  D["Voix / son stéréo / vibrations"]
  Y["YOLO TFLite (hors ligne, P2)"]
end
subgraph BACKEND["Backend FastAPI"]
  E["API Gateway"]
  FR["Frame Agent"]
  R["Intent Router"]
  F["Orchestrator"]
  G["Vision Agent"]
  MO["Money Agent"]
  H["Spatial Agent"]
  I["Personal Objects & Memory Agent"]
  J["Safety Agent"]
  LA["Language Agent"]
end
subgraph AI["Services IA"]
  K["YOLO26n"]
  KT["YOLO26n billets TND"]
  M["Qwen3-VL"]
  L["Depth Anything V2"]
  EMB["CLIP / DINOv2"]
  O["Reconnaissance vocale"]
end
subgraph STORAGE["Stockage"]
  P[("SQLite")]
end
GL --> CS
A --> CS
CS --> E
B --> O --> E
E --> FR --> R
R --> F
R --> G & MO & I
F --> G & H & I
G --> K & M
MO --> KT
H --> L
I --> EMB
I <--> P
G & MO & H & I --> J --> LA --> D
```

## 6. Spécifications des interfaces API

| **Méthode** | **Endpoint** | **Description** |
|---|---|---|
| GET | /api/health | Vérifier le backend |
| POST | /api/frame/check | Vérifier la qualité de l'image et renvoyer une consigne de cadrage |
| POST | /api/assistant/ask | Point d'entrée principal : audio ou texte + image, réponse complète |
| POST | /api/scene/analyze | Analyser une scène |
| POST | /api/money/recognize | Reconnaître et additionner les billets |
| POST | /api/place/describe | Décrire la disposition d'un lieu (salle, toilettes, guichet) |
| POST | /api/safety/scan | Détecter les dangers sur le passage (réponse prioritaire) |
| POST | /api/privacy/mode | Activer ou désactiver le mode confidentiel |
| POST | /api/objects/register | Enregistrer un objet personnel (3 à 5 images) |
| POST | /api/objects/find | Rechercher un objet personnel (image actuelle puis mémoire) |
| POST | /api/memory/save | Enregistrer une observation |
| POST | /api/memory/search | Rechercher une observation |

### 6.1. Exemple : POST /api/assistant/ask

**Entrée :** image, audio (ou texte transcrit), langue préférée.

**Sortie :**

```json
{
  "success": true,
  "intent": "find_object",
  "language": "derja",
  "camera_source": "phone",
  "frame_ok": true,
  "objects": [
    {
      "label": "chair",
      "personal_name": null,
      "clock_position": 10,
      "proximity": "near",
      "confidence": 0.94
    }
  ],
  "feedback": { "audio_pan": -0.7, "haptic_intensity": 0.6 },
  "hazard": null,
  "privacy_mode": false,
  "uncertainty": null,
  "spoken_response": "Fama korsi 3la sa3a 10, 9rib."
}
```

## 7. Conception de la base de données

### 7.1. Table User

| **Attribut** | **Type** | **Description** |
|---|---|---|
| id | INTEGER | Identifiant |
| username | TEXT | Nom d'utilisateur |
| preferred_language | TEXT | derja, ar ou fr |
| voice_speed | REAL | Vitesse de la voix |
| haptics_enabled | BOOLEAN | Vibrations activées |
| glasses_address | TEXT | Adresse des lunettes appairées (NULL si aucune) |
| created_at | DATETIME | Date de création |

### 7.2. Table Observation

| **Attribut** | **Type** | **Description** |
|---|---|---|
| id | INTEGER | Identifiant |
| user_id | INTEGER | Référence utilisateur |
| scene_description | TEXT | Description de la scène |
| image_reference | TEXT | Référence de l'image (NULL par défaut : image non conservée) |
| created_at | DATETIME | Date d'observation |

### 7.3. Table DetectedObject

| **Attribut** | **Type** | **Description** |
|---|---|---|
| id | INTEGER | Identifiant |
| observation_id | INTEGER | Référence observation |
| label | TEXT | Nom de l'objet |
| personal_object_id | INTEGER | Référence objet personnel (si reconnu) |
| clock_position | INTEGER | Position en heures d'horloge (9 à 3) |
| proximity | TEXT | very_near, near, far |
| confidence | REAL | Score de confiance |

### 7.4. Table PersonalObject

| **Attribut** | **Type** | **Description** |
|---|---|---|
| id | INTEGER | Identifiant |
| user_id | INTEGER | Référence utilisateur |
| name | TEXT | Nom donné par l'utilisateur (« sakchi », « mfeteh ») |
| base_label | TEXT | Classe YOLO associée (backpack, keys…) |
| created_at | DATETIME | Date d'enregistrement |

### 7.5. Table PersonalObjectEmbedding

| **Attribut** | **Type** | **Description** |
|---|---|---|
| id | INTEGER | Identifiant |
| personal_object_id | INTEGER | Référence objet personnel |
| vector | BLOB | Embedding CLIP/DINOv2 |
| created_at | DATETIME | Date de calcul |

## 8. Exigences non fonctionnelles

### 8.1. Performance

- Respect du budget de latence (section 5.2).
- Aucun appel inutile aux modèles grâce au routeur d'intention.
- Images redimensionnées avant envoi.
- Modèles légers privilégiés (YOLO26n, Depth Anything V2 Small).

### 8.2. Ergonomie et accessibilité

- Interaction vocale prioritaire ; l'écran entier sert de bouton.
- Compatibilité TalkBack.
- Réponses courtes : l'essentiel en une phrase, les détails sur demande (« zid » : encore).
- Retours non verbaux : son stéréo, vibrations, son d'attente.
- Contrastes élevés et grands éléments pour les personnes malvoyantes.

### 8.3. Langue et culture

- Derja par défaut, arabe et français disponibles.
- Vocabulaire local (« louage », « dinar », noms des administrations tunisiennes).
- Lecture des panneaux bilingues arabe/français.

### 8.4. Sécurité

- Protection des clés API (côté serveur uniquement).
- Communication HTTPS en production.
- Gestion des autorisations caméra et micro.
- Suppression possible des données utilisateur (« emsa7 kol chay » : efface tout).

### 8.5. Fiabilité

- Vérification des sorties des modèles par le Safety Agent.
- Incertitude toujours annoncée sous le seuil de confiance.
- Aucune instruction de déplacement ni distance en mètres.
- Mode dégradé en cas de perte de réseau (P2).
- Limitation des appels répétés aux agents.

### 8.6. Confidentialité

Voir aussi le mode confidentiel (section 3.11). Les images ne sont pas conservées par défaut ; seuls les objets détectés et leurs positions sont stockés. Les visages éventuellement présents ne sont ni identifiés ni enregistrés. La transmission de données à des services externes est limitée au strict nécessaire, et l'utilisateur en est informé.

## 9. Planning (ven. 18h → dim. 12h)

| **Créneau** | **Travaux** | **Livrable** |
|---|---|---|
| Ven 18h–20h | Architecture finale, environnements, tests rapides de la reconnaissance vocale en derja. Toute l'équipe : photos des billets (30 min) | Choix des modèles validé, dataset billets lancé |
| Ven 20h–00h | Développement parallèle : app caméra + voix, FastAPI, appel VLM, entraînement YOLO billets, routeur d'intention | Modules isolés fonctionnels |
| Sam 00h–04h | Session de nuit : première intégration de bout en bout (décrire + lire) | Premier flux complet téléphone → réponse vocale |
| Sam 04h–09h | Repos par roulement | — |
| Sam 09h–13h | Billets intégrés, guidage au cadrage, Mode Lieu (prompts salle/toilettes), réponses en derja | **MVP P0 complet** |
| Sam 13h–18h | Connexion lunettes + simulateur, Mode Sécurité, mode confidentiel, heures d'horloge + son stéréo + vibrations ; objets personnels ; mémoire | Fonctions P1 |
| **Sam 18h** | **Gel des fonctionnalités : plus aucune nouvelle fonction** | — |
| Sam 18h–22h | Stabilisation, mesures de latence, tests ; atelier pitch ; enregistrement de la vidéo de secours | Version stable + vidéo |
| Sam 22h–Dim 02h | Pitch deck, chiffres INS, test avec un utilisateur malvoyant si possible | Pitch deck v1 |
| Dim 08h–10h30 | Répétitions chronométrées de la démo et du pitch | Démo validée |
| Dim 11h–12h | Dépôt du projet | Livraison |

## 10. Répartition des responsabilités

#### Membre 1 – Architecte IA et Agentic AI

- Routeur d'intention multilingue.
- Orchestrator LangGraph, Safety Agent et Privacy Guard.
- Prompts du Place Agent (salle, toilettes, guichet).
- Language Agent : prompts de réponse en derja.
- Gestion des appels LLM et VLM.

#### Membre 2 – Computer Vision

- Fine-tuning YOLO sur les billets en dinars.
- Frame Agent (netteté, luminosité, cadrage).
- Spatial Agent (heures d'horloge, proximité, profondeur à la demande).
- Hazard Agent (obstacles au sol, détection de changement).
- Embeddings CLIP/DINOv2 pour les objets personnels.

#### Membre 3 – Backend, données et voix

- FastAPI, endpoints, validation Pydantic.
- Simulateur de lunettes (Flask + OpenCV, /capture et /status).
- Base SQLite, mémoire et recherche des objets personnels.
- Intégration reconnaissance vocale côté serveur.
- Mesure et optimisation de la latence.

#### Membre 4 – Développement mobile

- React Native / Expo, caméra, enregistrement audio.
- Module de connexion aux lunettes, source de caméra interchangeable et bascule automatique.
- Synthèse vocale, son stéréo, vibrations, son d'attente.
- Interface « un seul grand bouton », compatibilité TalkBack.
- Mode hors ligne TFLite (P2).

#### Membre 5 – Intégration, tests, impact et pitch

- Coordination de la collecte des photos de billets et du jeu de test.
- Tests fonctionnels et tests de bout en bout.
- Recherche des chiffres (INS) et contact d'une association de personnes aveugles.
- Vidéo de secours, pitch deck, scénario et répétitions de la démo.

## 11. Livrables attendus

- Une application Android fonctionnelle, avec module de connexion aux lunettes et bascule automatique.
- Un simulateur de lunettes.
- Un backend FastAPI.
- Une architecture agentique opérationnelle (routeur + orchestrateur + agents).
- Un modèle de reconnaissance des billets en dinars, avec ses résultats sur le jeu de test.
- Le module de guidage au cadrage.
- La description de scène et la lecture de texte arabe/français.
- Les directions en heures d'horloge avec son stéréo et vibrations.
- Le module « Mes objets » et la mémoire des observations.
- Le Mode Lieu (salle de formation, toilettes, guichet).
- Le Mode Sécurité (alertes d'obstacles au sol).
- Le mode confidentiel (distributeur, documents privés).
- L'interaction vocale en derja.
- Une documentation technique.
- Un pitch deck (problème, solution, IA, impact, déploiement).
- Une démonstration en direct et une vidéo de secours.

## 12. Scénario de démonstration (4 minutes)

**Personnage :** Amine, étudiant aveugle, arrive pour la première fois à Dauphine Tunis. Son sac à dos a été enregistré dans « Mes objets » avant la démo. Le téléphone est porté sur un support de poitrine pour imiter le point de vue des lunettes.

Les étapes 1 à 6 illustrent les trois utilités clés (**[A]** sécurité, **[B]** autonomie, **[C]** confidentialité) sur quelques exemples. L'étape 7 montre que l'assistant fonctionne sur des cas non préparés.

| **Étape** | **Action** | **Ce que le jury voit et entend** |
|---|---|---|
| 1. Salle de formation [B] | « Wasfli el blasa » en balayant la salle (première photo floue) | « Ne bouge pas, je reprends », puis forme de la salle, formateur à 12 heures, chaise libre à 2 heures |
| 2. Danger au sol [A] | Un membre de l'équipe pose un sac sur le passage ; « Fama 7aja 9oddemi ? » | Alerte prioritaire « Rod balek ! 7aja fel 9a3a 3la sa3a 12, 9rib barcha » + vibration forte |
| 3. Toilettes [B] | Photo du panneau bilingue puis d'une photo de toilettes (préparée) | Lecture « Toilettes Hommes / رجال » puis lavabo, savon et sèche-mains en heures d'horloge |
| 4. Distributeur [C] | Photo d'un écran de distributeur (imprimée ou affichée), puis clavier | Lecture de l'écran ; « Mode secret activé » : caméra en pause, l'écran du téléphone le montre au jury |
| 5. Payer [B] | Deux billets présentés à la caméra | « 3andek 30 dinar : 20 w 10 » |
| 6. Retrouver son sac [B] | « Win sakchi ? » | Bip qui s'accélère en visant le sac, puis « Sakchi 3la sa3a 2, b3id chwaya » |
| 7. Question libre du jury | Un membre du jury pose sa propre question ou montre un objet de son choix | Réponse correcte sur un cas non préparé : preuve que l'assistant est généraliste |

**Conseils :** projeter l'écran du téléphone et faire entendre l'audio dans la salle ; tester la démo dans les conditions de lumière de la salle du jury ; garder la vidéo de secours prête en cas de problème de réseau.

## 13. Critères de validation

| **Critère** | **Résultat attendu** |
|---|---|
| Guidage au cadrage | Image floue ou coupée détectée et consigne prononcée |
| Reconnaissance vocale | Commandes de démo comprises en derja dans au moins 8 cas sur 10 |
| Description de scène | Description correcte et courte |
| Lecture de texte | Panneau bilingue lu correctement |
| Billets | Au moins 95 % de bonnes reconnaissances sur le jeu de test |
| Spatial | Heure d'horloge cohérente, son stéréo du bon côté |
| Objets personnels | Sac de démo reconnu parmi d'autres sacs |
| Mémoire | Observation enregistrée et retrouvée avec sa date |
| Orchestration | Commandes fréquentes traitées sans LLM, questions ouvertes via l'orchestrateur |
| Latence | Objectifs de la section 5.2 respectés |
| Mode Lieu | Salle et toilettes de démo décrites correctement, et au moins 5 lieux variés non préparés décrits de façon utile |
| Connexion lunettes | Connexion au simulateur, puis bascule sur le téléphone en moins de 3 s après coupure, et retour automatique |
| Généralisation | Réponses pertinentes à des questions libres posées par des personnes extérieures à l'équipe |
| Mode Sécurité | Objet posé au sol détecté et alerte en moins d'1 seconde |
| Mode confidentiel | Caméra en pause pendant la saisie du code, aucune image envoyée (vérifiable dans les logs) |
| Sécurité | Incertitudes annoncées, aucune instruction de déplacement chiffrée |

## 14. Impact, déploiement et modèle économique

### 14.1. Impact attendu et indicateurs

Le pitch s'articule autour de trois promesses : **« Ne plus tomber. Ne plus attendre quelqu'un. Ne plus donner son code. »**

- **Sécurité :** obstacles signalés, chutes évitées déclarées par les utilisateurs testeurs.
- **Autonomie :** tâches réalisées sans accompagnant (s'installer dans une salle, utiliser des toilettes, payer, lire un courrier, retrouver un objet).
- **Confidentialité :** opérations sensibles réalisées sans partager son code ni ses documents avec un tiers.
- Temps nécessaire pour lire un panneau ou identifier un billet.
- Nombre d'utilisateurs actifs et de requêtes par jour.
- Taux de réponses avec incertitude (indicateur de fiabilité).
- Satisfaction des utilisateurs testeurs.

### 14.2. Déploiement

- Pilote dans une université (Dauphine Tunis) puis dans les administrations recevant du public.
- Partenariat avec une association tunisienne de personnes aveugles (par exemple l'Union Nationale des Aveugles de Tunisie, à contacter) pour les tests et la diffusion.
- Soutien institutionnel recherché auprès du PNUD et du ministère des Affaires sociales.

### 14.3. Modèle économique

- **Application gratuite pour les utilisateurs finaux**, utilisable avec un simple smartphone.
- **Lunettes en option**, à bas coût (module caméra Wi-Fi sur monture), financées par des associations, des programmes d'inclusion ou des employeurs.
- **Offre B2G / B2B :** licences pour les universités, administrations, banques et grandes surfaces (signalétique enregistrée, lieux décrits à l'avance, statistiques d'accessibilité).
- Financement par subventions et programmes d'inclusion (bailleurs internationaux, responsabilité sociale des entreprises).

## 15. Risques et plans de secours

| **Risque** | **Plan de secours** |
|---|---|
| Reconnaissance de la derja insuffisante | Questions en arabe ou en français, réponses toujours en derja ; commandes par mots-clés |
| Latence du modèle vision-langage trop élevée | Images plus petites, routeur d'intention, réponses en deux temps (« je regarde… ») |
| Jeu de données des billets insuffisant | Limiter à 3 valeurs (10, 20, 50 DT) bien maîtrisées |
| Objets personnels confondus | Seuil plus strict, réponse « je vois un sac, mais je ne suis pas sûr que ce soit le tien » |
| Obstacle non détecté (faux négatif) | Message clair : aide complémentaire à la canne ; seuil de détection bas pour les objets au sol (mieux vaut une fausse alerte qu'un oubli) |
| Inquiétude sur la caméra dans les toilettes ou au distributeur | Aucune image conservée, personnes jamais décrites, caméra coupée pendant la saisie du code, démonstration de ces règles au jury |
| Question du jury : « Où sont les lunettes ? » | Réponse transparente : module développé et testé sur simulateur, le téléphone est à la fois le secours et l'accès universel |
| Réseau instable le jour J | Vidéo de secours, partage de connexion du téléphone, fonctions hors ligne (P2) |
| Manque de temps | Respect strict des priorités P0 → P1 → P2 et du gel des fonctionnalités le samedi à 18h |

## 16. Limites et perspectives

### 16.1. Limites du prototype

- Pas de lunettes physiques dans le prototype : le module de connexion est validé avec un simulateur.
- La profondeur monoculaire reste approximative.
- Les performances dépendent de l'éclairage et de la caméra.
- La reconnaissance de la derja reste imparfaite.
- Les services cloud dépendent de la connexion Internet.
- La mémoire ne garantit pas la position actuelle des objets.
- L'application complète, sans les remplacer, la canne blanche et le chien-guide.

### 16.2. Perspectives d'évolution

> **Décision du 12 décembre :** pour tenir le gel des fonctionnalités, les éléments suivants sortent du prototype et deviennent des perspectives présentées dans le pitch : connexion aux lunettes et bascule automatique (étape 0 de la démo retirée), entraînement de YOLO sur les billets (le prototype reconnaît les billets avec le modèle vision-langage, chiffres mesurés à l'appui), « Mes objets », mémoire des observations, Depth Anything V2, mode hors ligne, orchestrateur LangGraph.

- Connexion aux lunettes Wi-Fi (simulateur, bascule automatique sur le téléphone en moins de 3 s, retour automatique).
- Fabrication d'un premier prototype de lunettes (monture + module caméra + batterie + écouteur à conduction osseuse).
- Reconnaissance des pièces de monnaie.
- Bouton d'urgence : envoi de la position à un proche après une chute.
- Mode continu avec détection d'obstacles en temps réel sur le téléphone.
- Cartographie intérieure des bâtiments partenaires (salles, bureaux, guichets).
- Lecture et explication des documents administratifs (factures, courriers).
- Audio spatial 3D et suivi de position (SLAM).
- Amélioration continue de la reconnaissance de la derja avec les données des utilisateurs consentants.

## 17. Conclusion

Avec Basira, il suffit de porter ses lunettes, ou simplement de prendre son téléphone, pour savoir où l'on est, ce qui nous entoure et comment s'y débrouiller : **en sécurité, en autonomie et sans exposer ses données personnelles**. Basira propose un assistant visuel ancré dans la réalité tunisienne : il comprend et parle la derja, reconnaît les dinars, lit la signalétique bilingue et retrouve les objets personnels de l'utilisateur. Son architecture agentique, rapide grâce au routeur d'intention et fiable grâce au Safety Agent, combine vision, intelligence spatiale, mémoire et voix pour produire des réponses courtes, utiles et honnêtes sur leurs incertitudes.

Dans le cadre du Hackathon Dauphine 2026 – AI for Inclusion, Basira démontre comment l'IA peut réduire concrètement les barrières rencontrées au quotidien par les personnes aveugles et malvoyantes.

**Basira (بصيرة) : voir au-delà du regard.**
