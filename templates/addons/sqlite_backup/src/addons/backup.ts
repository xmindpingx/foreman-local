import { DATA } from './config';
import { Platform } from 'react-native';
import * as Sharing from 'expo-sharing';
import * as DocumentPicker from 'expo-document-picker';

export function backupFileName(now: Date, prefix: string = 'todos'): string {
  const p = (n: number) => String(n).padStart(2, '0');
  const day = `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`;
  const time = `${p(now.getHours())}${p(now.getMinutes())}${p(now.getSeconds())}`;
  return `${prefix}-${day}-${time}.db`;
}

// Opens the share sheet for a copy of the database file. Returns false where sharing is not available.
export async function shareBackup(path: string): Promise<boolean> {
  if (Platform.OS === 'web') return false;
  if (!(await Sharing.isAvailableAsync())) return false;
  await Sharing.shareAsync(path, { mimeType: 'application/octet-stream', UTI: 'public.database' });
  return true;
}

// Lets the person pick a backup file. Returns its local URI, or null when they cancel.
export async function pickRestoreFile(): Promise<string | null> {
  const picked = await DocumentPicker.getDocumentAsync({ type: '*/*', copyToCacheDirectory: true });
  if (picked.canceled || !picked.assets?.length) return null;
  return picked.assets[0].uri;
}

// Replaces the live database with the picked file. The app passes the copy step in as replaceDatabase.
export async function restoreBackup(
  pickedUri: string | null,
  replaceDatabase: (fromUri: string) => Promise<void>,
): Promise<boolean> {
  if (!pickedUri) return false;
  await replaceDatabase(pickedUri);
  return true;
}

// The backup file name with the prefix set in config (DATA.backupPrefix).
export function todoBackupFileName(now: Date): string {
  return backupFileName(now, DATA.backupPrefix);
}
