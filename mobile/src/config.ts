// Seul fichier de configuration de l'appli.

// Adresse du portable qui fait tourner le backend, sur le MÊME Wi-Fi que le téléphone.
// Pour la trouver sur le portable : `ipconfig` (Windows), ligne « Adresse IPv4 ».
export const BACKEND_URL = 'http://192.168.4.21:8000';

export type Language = 'derja' | 'ar' | 'fr';

// Langue utilisée sans question claire, et pour les messages de l'appli.
export const PREFERRED_LANGUAGE: Language = 'derja';

// Au-delà, on considère que le réseau ne répond pas.
export const REQUEST_TIMEOUT_MS = 20000;
// Tour de la salle : jusqu'à 10 photos envoyées d'un coup, il faut plus de temps.
export const SCAN_TIMEOUT_MS = 60000;

// Photo floue ou sombre : nombre de nouvelles photos avant d'abandonner.
export const MAX_FRAME_RETRIES = 2;

// Guidage temps réel : durée maximale, et délai avant de répéter la même consigne.
export const GUIDE_MAX_MS = 120000;
export const GUIDE_REPEAT_MS = 5000;

// Question vocale : en dessous de cette durée, ou si le son le plus fort reste sous ce niveau
// (dB, 0 = maximum du micro), rien n'est envoyé et l'appli demande de répéter.
// Les lignes [perf] donnent speech_ms et peak_db pour régler ces seuils.
export const MIN_SPEECH_MS = 500;
export const SILENCE_DB = -40;
