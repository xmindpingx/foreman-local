// Placeholder tiles for the gallery screen. Real photos replace these later.
export function placeholderTiles(count: number): { id: string; label: string }[] {
  const n = Math.max(0, Math.min(24, Math.floor(count)));
  return Array.from({ length: n }, (_, i) => ({ id: `tile-${i + 1}`, label: `Photo ${i + 1}` }));
}
