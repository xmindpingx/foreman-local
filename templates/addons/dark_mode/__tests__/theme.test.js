import { pickTheme } from '../src/addons/theme';

describe('pickTheme', () => {
  it('follows a dark phone setting', () => {
    expect(pickTheme('dark')).toBe('dark');
  });
  it('is light for a light phone setting', () => {
    expect(pickTheme('light')).toBe('light');
  });
  it('is light when the setting is unknown', () => {
    expect(pickTheme(null)).toBe('light');
    expect(pickTheme(undefined)).toBe('light');
  });
});
