// Empreinte, visage ou code du téléphone (expo-local-authentication).
// Tout se passe dans le téléphone : l'appli ne reçoit que « réussi » ou « échoué ».
import * as LocalAuthentication from 'expo-local-authentication';

export type AuthResult = 'ok' | 'failed' | 'cancelled' | 'unavailable';

// Empreinte ou visage enregistré sur le téléphone ?
export async function hasBiometrics(): Promise<boolean> {
  try {
    return (await LocalAuthentication.hasHardwareAsync()) && (await LocalAuthentication.isEnrolledAsync());
  } catch {
    return false;
  }
}

// Le téléphone a-t-il au moins un verrouillage (code, schéma, empreinte) ?
export async function hasDeviceLock(): Promise<boolean> {
  try {
    return (await LocalAuthentication.getEnrolledLevelAsync()) !== LocalAuthentication.SecurityLevel.NONE;
  } catch {
    return false;
  }
}

// allowCode : le téléphone propose aussi son code / schéma si l'empreinte ne marche pas.
export async function authenticate(prompt: string, allowCode: boolean): Promise<AuthResult> {
  if (!(allowCode ? await hasDeviceLock() : await hasBiometrics())) return 'unavailable';
  try {
    const result = await LocalAuthentication.authenticateAsync({
      promptMessage: prompt,
      cancelLabel: 'Annuler',
      disableDeviceFallback: !allowCode,
    });
    if (result.success) return 'ok';
    return result.error === 'user_cancel' || result.error === 'system_cancel' || result.error === 'app_cancel'
      ? 'cancelled'
      : 'failed';
  } catch {
    return 'failed';
  }
}
