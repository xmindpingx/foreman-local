import { placeholderTiles } from '../src/addons/gallery';

describe('placeholderTiles', () => {
  it('makes numbered tiles', () => {
    expect(placeholderTiles(2)).toEqual([
      { id: 'tile-1', label: 'Photo 1' },
      { id: 'tile-2', label: 'Photo 2' },
    ]);
  });
  it('clamps the count', () => {
    expect(placeholderTiles(-3)).toEqual([]);
    expect(placeholderTiles(100)).toHaveLength(24);
  });
});
