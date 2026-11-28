import * as SQLite from 'expo-sqlite';

import { CREATE_TODOS_TABLE, SqlDb } from './todo-sql';

const DB_NAME = 'todos.db';

// Opens the on-device database once and creates the table if it is missing.
// The database file stays on the device; nothing is sent to a server.
let opening: Promise<SqlDb> | null = null;

export function ensureTodoDatabase(): Promise<SqlDb> {
  if (!opening) {
    opening = (async () => {
      const db = await SQLite.openDatabaseAsync(DB_NAME);
      await db.execAsync(CREATE_TODOS_TABLE);
      return db;
    })();
    // If opening fails, allow a retry on the next call instead of caching the failure.
    opening.catch(() => {
      opening = null;
    });
  }
  return opening;
}
