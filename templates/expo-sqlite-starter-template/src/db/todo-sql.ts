// SQL for the to-do table. No native code in this file, so tests can run it without a device.

export type SqlParam = string | number | null;

// The subset of an expo-sqlite database these helpers use. Tests pass a fake with the same shape.
export type SqlDb = {
  execAsync(sql: string): Promise<void>;
  runAsync(sql: string, params?: SqlParam[]): Promise<{ lastInsertRowId: number; changes: number }>;
  getAllAsync<T>(sql: string, params?: SqlParam[]): Promise<T[]>;
};

export type TodoRow = { id: number; text: string; done: number };

export const CREATE_TODOS_TABLE = `
CREATE TABLE IF NOT EXISTS todos (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  text TEXT NOT NULL,
  done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
);`;

export async function insertTodo(db: SqlDb, text: string): Promise<number | null> {
  const clean = text.trim();
  if (!clean) return null;
  // Parameters are bound, never pasted into the SQL string.
  const result = await db.runAsync('INSERT INTO todos (text, done) VALUES (?, 0)', [clean]);
  return result.lastInsertRowId;
}

export async function listTodos(db: SqlDb): Promise<{ id: number; text: string; done: boolean }[]> {
  const rows = await db.getAllAsync<TodoRow>('SELECT id, text, done FROM todos ORDER BY id');
  return rows.map((r) => ({ id: r.id, text: r.text, done: r.done !== 0 }));
}

export async function toggleTodoRow(db: SqlDb, id: number): Promise<void> {
  await db.runAsync('UPDATE todos SET done = CASE done WHEN 0 THEN 1 ELSE 0 END WHERE id = ?', [id]);
}

export async function deleteTodoRow(db: SqlDb, id: number): Promise<void> {
  await db.runAsync('DELETE FROM todos WHERE id = ?', [id]);
}
