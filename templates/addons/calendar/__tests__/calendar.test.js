import { buildCalendarLink } from '../src/addons/calendar';

describe('buildCalendarLink', () => {
  it('fills in the title and a 30 minute event', () => {
    const link = buildCalendarLink('Pay rent', new Date(Date.UTC(2026, 10, 28, 15, 0)));
    expect(link.startsWith('https://calendar.google.com/calendar/render?action=TEMPLATE')).toBe(true);
    expect(link).toContain('text=Pay%20rent');
    expect(link).toContain(encodeURIComponent('20261128T150000Z/20261128T153000Z'));
  });
  it('takes the length in minutes', () => {
    const link = buildCalendarLink('Call', new Date(Date.UTC(2026, 10, 28, 15, 0)), 60);
    expect(link).toContain(encodeURIComponent('20261128T150000Z/20261128T160000Z'));
  });
});
