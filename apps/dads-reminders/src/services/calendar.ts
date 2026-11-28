import * as Calendar from 'expo-calendar';
import { Platform } from 'react-native';

// Calendar access is native only. On web every call returns null.

// Adds a 30-minute event to the first writable calendar. Returns the event id, or null when not added.
export async function addTaskToCalendar(title: string, when: Date): Promise<string | null> {
  if (Platform.OS === 'web') return null;
  const { status } = await Calendar.requestCalendarPermissionsAsync();
  if (status !== 'granted') return null;
  const calendars = await Calendar.getCalendarsAsync(Calendar.EntityTypes.EVENT);
  const writable = calendars.find((c) => c.allowsModifications);
  if (!writable) return null;
  return Calendar.createEventAsync(writable.id, {
    title,
    startDate: when,
    endDate: new Date(when.getTime() + 30 * 60 * 1000),
  });
}
