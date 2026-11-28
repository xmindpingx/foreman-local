import { DATA } from './config';

// Search over one text column with SQL LIKE. Works in expo-sqlite on native and on web.
// % and _ typed by the person are matched literally, not as wildcards.
export function escapeLike(term: string): string {
  return term.replace(/[\\%_]/g, (c) => '\\' + c);
}

export function buildLikeSearch(table: string, column: string, term: string): { sql: string; params: string[] } {
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(table) || !/^[A-Za-z_][A-Za-z0-9_]*$/.test(column)) {
    throw new Error('table and column names must be plain identifiers');
  }
  return {
    sql: `SELECT * FROM ${table} WHERE ${column} LIKE ? ESCAPE '\\'`,
    params: [`%${escapeLike(term.trim())}%`],
  };
}

export type QueryDb = { getAllAsync: (sql: string, params: string[]) => Promise<unknown[]> };

export async function searchRows(db: QueryDb, table: string, column: string, term: string): Promise<unknown[]> {
  if (!term.trim()) return [];
  const q = buildLikeSearch(table, column, term);
  return db.getAllAsync(q.sql, q.params);
}

// Searches the to-do titles using the table and column set in config (DATA).
export function searchTodos(db: QueryDb, term: string): Promise<unknown[]> {
  return searchRows(db, DATA.table, DATA.titleColumn, term);
}
