import { buildContactLinks } from '../src/addons/contact';

const full = { phone: '(480) 512-1783', address: '31 W 2nd Street, Mesa, AZ', website: 'example.com' };

describe('buildContactLinks', () => {
  it('builds phone, map and website links from the given details', () => {
    const links = buildContactLinks(full, 'all');
    expect(links.map((l) => l.label)).toEqual(['Call', 'Map', 'Website']);
    expect(links[0].url).toBe('tel:+14805121783');
    expect(links[1].url).toContain('maps.google.com');
    expect(links[2].url).toBe('https://example.com');
  });
  it('keeps only the website in web_only mode', () => {
    expect(buildContactLinks(full, 'web_only').map((l) => l.label)).toEqual(['Website']);
  });
  it('makes no link for blank details', () => {
    expect(buildContactLinks({ phone: '', address: ' ', website: '' }, 'all')).toEqual([]);
  });
});
