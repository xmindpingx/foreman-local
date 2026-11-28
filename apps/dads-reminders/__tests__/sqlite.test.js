import {
  CREATE_TODOS_TABLE,
  deleteTodoRow,
  escapeLike,
  insertTodo,
  listTodos,
  setPriorityRow,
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
        rows.push({ id, text: params[0], done: 0, priority: params[1] });
        return { lastInsertRowId: id, changes: 1 };
      }
      if (sql.startsWith('UPDATE todos SET done')) {
        rows = rows.map((r) => (r.id === params[0] ? { ...r, done: r.done ? 0 : 1 } : r));
        return { lastInsertRowId: 0, changes: 1 };
      }
      if (sql.startsWith('UPDATE todos SET priority')) {
        rows = rows.map((r) => (r.id === params[1] ? { ...r, priority: params[0] } : r));
        return { lastInsertRowId: 0, changes: 1 };
      }
      if (sql.startsWith('DELETE')) {
        rows = rows.filter((r) => r.id !== params[0]);
        return { lastInsertRowId: 0, changes: 1 };
      }
      throw new Error('unexpected statement: ' + sql);
    },
    async getAllAsync(sql, params = []) {
      calls.push({ sql, params });
      let out = rows.map((r) => ({ ...r }));
      if (params.length) {
        // Mirrors the LIKE filter for the fake: the bound pattern is %term%.
        const needle = params[0].slice(1, -1).replace(/\\(.)/g, '$1').toLowerCase();
        out = out.filter((r) => r.text.toLowerCase().includes(needle));
      }
      return out;
    },
  };
}

describe('to-do SQL helpers', () => {
  it('creates the table with done and priority limited to allowed values', () => {
    expect(CREATE_TODOS_TABLE).toMatch(/CREATE TABLE IF NOT EXISTS todos/);
    expect(CREATE_TODOS_TABLE).toMatch(/CHECK \(done IN \(0, 1\)\)/);
    expect(CREATE_TODOS_TABLE).toMatch(/CHECK \(priority IN \(1, 2, 3\)\)/);
  });

  it('inserts a trimmed to-do with bound parameters and normal priority by default', async () => {
    const db = fakeDb();
    const id = await insertTodo(db, '  buy milk  ');
    expect(id).toBe(1);
    expect(db.calls[0].params).toEqual(['buy milk', 2]);
    expect(db.calls[0].sql).not.toContain('buy milk');
  });

  it('ignores blank text and writes nothing', async () => {
    const db = fakeDb();
    expect(await insertTodo(db, '   ')).toBeNull();
    expect(db.calls).toHaveLength(0);
  });

  it('lists to-dos with done as a boolean and priority as a number', async () => {
    const db = fakeDb();
    await insertTodo(db, 'a', 3);
    await insertTodo(db, 'b');
    await toggleTodoRow(db, 2);
    expect(await listTodos(db)).toEqual([
      { id: 1, text: 'a', done: false, priority: 3 },
      { id: 2, text: 'b', done: true, priority: 2 },
    ]);
  });

  it('changes priority by id', async () => {
    const db = fakeDb();
    await insertTodo(db, 'a');
    await setPriorityRow(db, 1, 1);
    expect(db.rows()[0].priority).toBe(1);
  });

  it('searches by text and matches LIKE wildcards literally', async () => {
    const db = fakeDb();
    await insertTodo(db, 'pay rent');
    await insertTodo(db, 'call mom');
    const found = await listTodos(db, 'RENT');
    expect(found.map((t) => t.text)).toEqual(['pay rent']);
    expect(escapeLike('50%_off')).toBe('50\\%\\_off');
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
