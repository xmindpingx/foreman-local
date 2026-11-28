import { aboutShowsLinks } from '../src/addons/about';

describe('aboutShowsLinks', () => {
  it('shows links only when the about page was set to show them', () => {
    expect(aboutShowsLinks('name_description_links')).toBe(true);
    expect(aboutShowsLinks('name_description')).toBe(false);
    expect(aboutShowsLinks(undefined)).toBe(false);
  });
});
