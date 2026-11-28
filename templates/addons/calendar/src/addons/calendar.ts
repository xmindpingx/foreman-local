import { Linking } from 'react-native';

function stamp(d: Date): string {
  return d.toISOString().replace(/[-:]/g, '').replace(/\.\d{3}Z$/, 'Z');
}

// A link that opens the phone's calendar with the event filled in. It needs no calendar permission;
// the person confirms the event in their own calendar app.
export function buildCalendarLink(title: string, start: Date, minutes = 30): string {
  const end = new Date(start.getTime() + minutes * 60000);
  const text = encodeURIComponent(title);
  const dates = encodeURIComponent(`${stamp(start)}/${stamp(end)}`);
  return `https://calendar.google.com/calendar/render?action=TEMPLATE&text=${text}&dates=${dates}`;
}

export function openCalendarLink(title: string, start: Date): Promise<void> {
  return Linking.openURL(buildCalendarLink(title, start));
}
