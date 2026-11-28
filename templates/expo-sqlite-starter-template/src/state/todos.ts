import { useEffect, useSyncExternalStore } from 'react';

import { ensureTodoDatabase } from '../db/database';
import { deleteTodoRow, insertTodo, listTodos, SqlDb, toggleTodoRow } from '../db/todo-sql';

export type { Todo } from './todo-list';
export { addTodo, toggleTodo, removeTodo, visibleTodos } from './todo-list';
import type { Todo } from './todo-list';

// Store shared by the screens. Each change is written to SQLite first, then the cached list is reloaded.
let db: SqlDb | null = null;
let items: Todo[] = [];
const listeners = new Set<() => void>();

function emit() {
  listeners.forEach((l) => l());
}

export function getTodos(): Todo[] {
  return items;
}

export function attachTodoDatabase(database: SqlDb): void {
  db = database;
}

export async function refreshTodos(): Promise<void> {
  if (!db) return;
  items = await listTodos(db);
  emit();
}

export async function addTodoItem(text: string): Promise<void> {
  if (!db) return;
  await insertTodo(db, text);
  await refreshTodos();
}

export async function toggleTodoItem(id: number): Promise<void> {
  if (!db) return;
  await toggleTodoRow(db, id);
  await refreshTodos();
}

export async function removeTodoItem(id: number): Promise<void> {
  if (!db) return;
  await deleteTodoRow(db, id);
  await refreshTodos();
}

export function subscribeTodos(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

// Opens the database the first time a screen mounts, then loads the list.
export function useTodos(): Todo[] {
  useEffect(() => {
    let active = true;
    ensureTodoDatabase()
      .then((database) => {
        if (!active) return;
        attachTodoDatabase(database);
        return refreshTodos();
      })
      .catch(() => {
        // The screen keeps showing the last loaded list; the next mount retries.
      });
    return () => {
      active = false;
    };
  }, []);
  return useSyncExternalStore(subscribeTodos, getTodos, getTodos);
}

export function resetTodosForTests(): void {
  db = null;
  items = [];
  emit();
}
