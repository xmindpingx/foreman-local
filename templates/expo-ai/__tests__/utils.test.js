import { cn } from '../src/lib/utils';

describe('cn class helper', () => {
  it('joins class names and drops falsy values', () => {
    expect(cn('p-2', false, 'text-sm')).toBe('p-2 text-sm');
  });

  it('keeps the last conflicting tailwind class', () => {
    expect(cn('p-2', 'p-4')).toBe('p-4');
  });
});
