// Seul fichier de configuration de l'appli.

// Adresse du portable qui fait tourner le backend, sur le MÊME Wi-Fi que le téléphone.
// Pour la trouver sur le portable : `ipconfig` (Windows), ligne « Adresse IPv4 ».
export const BACKEND_URL = 'http://192.168.4.21:8000';

export type Language = 'derja' | 'ar' | 'fr';

// Langue utilisée sans question claire, et pour les messages de l'appli.
export const PREFERRED_LANGUAGE: Language = 'derja';

// Au-delà, on considère que le réseau ne répond pas.
export const REQUEST_TIMEOUT_MS = 20000;

// Photo floue ou sombre : nombre de nouvelles photos avant d'abandonner.
export const MAX_FRAME_RETRIES = 2;

// Guidage temps réel : durée maximale, et délai avant de répéter la même consigne.
export const GUIDE_MAX_MS = 120000;
export const GUIDE_REPEAT_MS = 5000;
