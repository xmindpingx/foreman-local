import { buildLikeSearch, escapeLike, searchRows, searchTodos } from '../src/addons/search';

describe('escapeLike', () => {
  it('escapes the wildcard characters and the escape character', () => {
    expect(escapeLike('50%_off\\')).toBe('50\\%\\_off\\\\');
  });
});

describe('buildLikeSearch', () => {
  it('wraps the trimmed term in % and uses an escape clause', () => {
    const q = buildLikeSearch('todos', 'title', '  milk ');
    expect(q.sql).toBe("SELECT * FROM todos WHERE title LIKE ? ESCAPE '\\'");
    expect(q.params).toEqual(['%milk%']);
  });
  it('rejects table or column names that are not plain identifiers', () => {
    expect(() => buildLikeSearch('todos; drop', 'title', 'x')).toThrow();
  });
});

describe('searchRows', () => {
  it('returns nothing for a blank term without querying', async () => {
    const db = { getAllAsync: jest.fn(async () => []) };
    expect(await searchRows(db, 'todos', 'title', '   ')).toEqual([]);
    expect(db.getAllAsync).not.toHaveBeenCalled();
  });
  it('queries with the built SQL', async () => {
    const db = { getAllAsync: jest.fn(async () => [{ id: 1 }]) };
    expect(await searchRows(db, 'todos', 'title', 'milk')).toEqual([{ id: 1 }]);
    expect(db.getAllAsync).toHaveBeenCalledWith(expect.stringContaining('LIKE ?'), ['%milk%']);
  });
});

describe('searchTodos', () => {
  it('searches the table and column named in config', async () => {
    const db = { getAllAsync: jest.fn(async () => []) };
    await searchTodos(db, 'milk');
    expect(db.getAllAsync).toHaveBeenCalledWith(expect.stringContaining('FROM todos WHERE title LIKE ?'), ['%milk%']);
  });
});
