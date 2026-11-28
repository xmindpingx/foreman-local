import {
  CREATE_TODOS_TABLE,
  deleteTodoRow,
  insertTodo,
  listTodos,
  toggleTodoRow,
} from '../src/db/todo-sql';

// A fake database that records each statement and keeps rows in memory.
function fakeDb() {
  const calls = [];
  let rows = [];
  let nextId = 1;
  return {
    calls,
    rows: () => rows,
    async execAsync(sql) {
      calls.push({ sql, params: [] });
    },
    async runAsync(sql, params = []) {
      calls.push({ sql, params });
      if (sql.startsWith('INSERT')) {
        const id = nextId++;
        rows.push({ id, text: params[0], done: 0 });
        return { lastInsertRowId: id, changes: 1 };
      }
      if (sql.startsWith('UPDATE')) {
        rows = rows.map((r) => (r.id === params[0] ? { ...r, done: r.done ? 0 : 1 } : r));
        return { lastInsertRowId: 0, changes: 1 };
      }
      if (sql.startsWith('DELETE')) {
        rows = rows.filter((r) => r.id !== params[0]);
        return { lastInsertRowId: 0, changes: 1 };
      }
      throw new Error('unexpected statement: ' + sql);
    },
    async getAllAsync(sql) {
      calls.push({ sql, params: [] });
      return rows.map((r) => ({ ...r }));
    },
  };
}

describe('to-do SQL helpers', () => {
  it('creates the table with a done flag limited to 0 or 1', () => {
    expect(CREATE_TODOS_TABLE).toMatch(/CREATE TABLE IF NOT EXISTS todos/);
    expect(CREATE_TODOS_TABLE).toMatch(/CHECK \(done IN \(0, 1\)\)/);
  });

  it('inserts a trimmed to-do with bound parameters', async () => {
    const db = fakeDb();
    const id = await insertTodo(db, '  buy milk  ');
    expect(id).toBe(1);
    expect(db.calls[0].params).toEqual(['buy milk']);
    expect(db.calls[0].sql).not.toContain('buy milk');
  });

  it('ignores blank text and writes nothing', async () => {
    const db = fakeDb();
    expect(await insertTodo(db, '   ')).toBeNull();
    expect(db.calls).toHaveLength(0);
  });

  it('lists to-dos in insertion order with done as a boolean', async () => {
    const db = fakeDb();
    await insertTodo(db, 'a');
    await insertTodo(db, 'b');
    await toggleTodoRow(db, 2);
    expect(await listTodos(db)).toEqual([
      { id: 1, text: 'a', done: false },
      { id: 2, text: 'b', done: true },
    ]);
  });

  it('toggles and deletes by id', async () => {
    const db = fakeDb();
    await insertTodo(db, 'a');
    await toggleTodoRow(db, 1);
    expect(db.rows()[0].done).toBe(1);
    await deleteTodoRow(db, 1);
    expect(db.rows()).toEqual([]);
  });
});
