import { Platform } from 'react-native';
import * as Notifications from 'expo-notifications';
import { reminderTime, scheduleReminder } from '../src/addons/notifications';

jest.mock('expo-notifications', () => ({
  getPermissionsAsync: jest.fn(),
  requestPermissionsAsync: jest.fn(),
  scheduleNotificationAsync: jest.fn(),
  SchedulableTriggerInputTypes: { DATE: 'date' },
}));

const mocked = Notifications;
const when = new Date(Date.UTC(2026, 10, 28, 16, 0));

describe('scheduleReminder', () => {
  beforeEach(() => jest.clearAllMocks());

  it('schedules when permission is already granted', async () => {
    mocked.getPermissionsAsync.mockResolvedValue({ granted: true });
    expect(await scheduleReminder('Pay rent', 'Due today', when)).toBe('scheduled');
    expect(mocked.scheduleNotificationAsync).toHaveBeenCalledWith({
      content: { title: 'Pay rent', body: 'Due today' },
      trigger: { type: 'date', date: when },
    });
  });

  it('asks for permission and does not schedule when refused', async () => {
    mocked.getPermissionsAsync.mockResolvedValue({ granted: false });
    mocked.requestPermissionsAsync.mockResolvedValue({ granted: false });
    expect(await scheduleReminder('Pay rent', 'Due today', when)).toBe('denied');
    expect(mocked.scheduleNotificationAsync).not.toHaveBeenCalled();
  });

  it('does nothing on the web build', async () => {
    jest.replaceProperty(Platform, 'OS', 'web');
    expect(await scheduleReminder('Pay rent', 'Due today', when)).toBe('unsupported');
    expect(mocked.scheduleNotificationAsync).not.toHaveBeenCalled();
  });
});

describe('reminderTime', () => {
  it('uses the hour from config when none is given', () => {
    const t = reminderTime(new Date(2026, 10, 28, 7, 30));
    expect(t.getHours()).toBe(9);
    expect(t.getMinutes()).toBe(0);
  });
  it('uses the hour it is given', () => {
    expect(reminderTime(new Date(2026, 10, 28), 18).getHours()).toBe(18);
  });
});
