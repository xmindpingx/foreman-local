// Picks the colour theme from the phone's own setting. Anything other than "dark" is light.
export type Theme = 'light' | 'dark';

export function pickTheme(system: string | null | undefined): Theme {
  return system === 'dark' ? 'dark' : 'light';
}
