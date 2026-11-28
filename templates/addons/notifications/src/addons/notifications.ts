import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { REMINDER_HOUR } from './config';

export type ReminderResult = 'scheduled' | 'denied' | 'unsupported';

// Asks for permission only when it is not granted yet. The web build has no notifications.
export async function ensureReminderPermission(): Promise<boolean> {
  if (Platform.OS === 'web') return false;
  const current = await Notifications.getPermissionsAsync();
  if (current.granted) return true;
  const asked = await Notifications.requestPermissionsAsync();
  return asked.granted;
}

// Schedules one on-device reminder for the given time.
export async function scheduleReminder(title: string, body: string, when: Date): Promise<ReminderResult> {
  if (Platform.OS === 'web') return 'unsupported';
  if (!(await ensureReminderPermission())) return 'denied';
  await Notifications.scheduleNotificationAsync({
    content: { title, body },
    trigger: { type: Notifications.SchedulableTriggerInputTypes.DATE, date: when },
  });
  return 'scheduled';
}

// The time of a reminder on the given day, at the hour set in config (REMINDER_HOUR).
export function reminderTime(day: Date, hour: number = REMINDER_HOUR): Date {
  const d = new Date(day);
  d.setHours(hour, 0, 0, 0);
  return d;
}
