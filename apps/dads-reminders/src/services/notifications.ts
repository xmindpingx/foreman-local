import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

// Reminders are native only. On web there are no scheduled notifications, so every call returns null.

export async function requestReminderPermission(): Promise<boolean> {
  if (Platform.OS === 'web') return false;
  const { status } = await Notifications.requestPermissionsAsync();
  return status === 'granted';
}

// Daily 9:00 reminder for a high-priority to-do. Returns the notification id, or null when not scheduled.
export async function scheduleHighPriorityReminder(text: string): Promise<string | null> {
  if (Platform.OS === 'web') return null;
  if (!(await requestReminderPermission())) return null;
  return Notifications.scheduleNotificationAsync({
    content: { title: 'High priority to-do', body: text },
    trigger: {
      type: Notifications.SchedulableTriggerInputTypes.DAILY,
      hour: 9,
      minute: 0,
    },
  });
}

// Shows a notice now, used by the background check.
export async function notifyOpenHighPriority(count: number): Promise<void> {
  if (Platform.OS === 'web' || count < 1) return;
  if (!(await requestReminderPermission())) return;
  await Notifications.scheduleNotificationAsync({
    content: {
      title: 'Focus',
      body: `${count} high-priority to-do${count === 1 ? '' : 's'} still open`,
    },
    trigger: null,
  });
}
