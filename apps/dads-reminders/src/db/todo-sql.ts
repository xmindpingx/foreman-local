// SQL for the to-do table. No native code in this file, so tests can run it without a device.

export type SqlParam = string | number | null;

// The subset of an expo-sqlite database these helpers use. Tests pass a fake with the same shape.
export type SqlDb = {
  execAsync(sql: string): Promise<void>;
  runAsync(sql: string, params?: SqlParam[]): Promise<{ lastInsertRowId: number; changes: number }>;
  getAllAsync<T>(sql: string, params?: SqlParam[]): Promise<T[]>;
};

// 1 = low, 2 = normal, 3 = high.
export type Priority = 1 | 2 | 3;

export type TodoRow = { id: number; text: string; done: number; priority: number };

export const CREATE_TODOS_TABLE = `
CREATE TABLE IF NOT EXISTS todos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  text TEXT NOT NULL,
  done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
  priority INTEGER NOT NULL DEFAULT 2 CHECK (priority IN (1, 2, 3))
);`;

const SELECT_TODOS = 'SELECT id, text, done, priority FROM todos';

export async function insertTodo(db: SqlDb, text: string, priority: Priority = 2): Promise<number | null> {
  const clean = text.trim();
  if (!clean) return null;
  // Parameters are bound, never pasted into the SQL string.
  const result = await db.runAsync('INSERT INTO todos (text, done, priority) VALUES (?, 0, ?)', [clean, priority]);
  return result.lastInsertRowId;
}

// Escapes LIKE wildcards so a search for "50%" matches that text literally.
export function escapeLike(term: string): string {
  return term.replace(/[\\%_]/g, (c) => '\\' + c);
}

// Lists to-dos, high priority first. A non-empty query filters by text inside SQLite.
export async function listTodos(db: SqlDb, query = '') {
  const term = query.trim();
  const rows = term
    ? await db.getAllAsync<TodoRow>(
        `${SELECT_TODOS} WHERE text LIKE ? ESCAPE '\\' ORDER BY priority DESC, id`,
        [`%${escapeLike(term)}%`],
      )
    : await db.getAllAsync<TodoRow>(`${SELECT_TODOS} ORDER BY priority DESC, id`);
  return rows.map((r) => ({ id: r.id, text: r.text, done: r.done !== 0, priority: r.priority as Priority }));
}

export async function toggleTodoRow(db: SqlDb, id: number): Promise<void> {
  await db.runAsync('UPDATE todos SET done = CASE done WHEN 0 THEN 1 ELSE 0 END WHERE id = ?', [id]);
}

export async function setPriorityRow(db: SqlDb, id: number, priority: Priority): Promise<void> {
  await db.runAsync('UPDATE todos SET priority = ? WHERE id = ?', [priority, id]);
}

export async function deleteTodoRow(db: SqlDb, id: number): Promise<void> {
  await db.runAsync('DELETE FROM todos WHERE id = ?', [id]);
}
