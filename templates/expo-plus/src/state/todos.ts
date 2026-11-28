import { useSyncExternalStore } from 'react';

export type Todo = { id: number; text: string; done: boolean };

// Pure list operations. They return new arrays and never mutate their input.
export function addTodo(list: Todo[], text: string, id: number): Todo[] {
  const clean = text.trim();
  if (!clean) return list;
  return [...list, { id, text: clean, done: false }];
}

export function toggleTodo(list: Todo[], id: number): Todo[] {
  return list.map((t) => (t.id === id ? { ...t, done: !t.done } : t));
}

export function removeTodo(list: Todo[], id: number): Todo[] {
  return list.filter((t) => t.id !== id);
}

export function visibleTodos(list: Todo[], hideCompleted: boolean): Todo[] {
  return hideCompleted ? list.filter((t) => !t.done) : list;
}

// In-memory store shared by the screens. Nothing is saved to disk or a server.
let items: Todo[] = [];
let nextId = 1;
const listeners = new Set<() => void>();

function emit() {
  listeners.forEach((l) => l());
}

export function getTodos(): Todo[] {
  return items;
}

export function addTodoItem(text: string): void {
  const before = items.length;
  items = addTodo(items, text, nextId);
  if (items.length !== before) {
    nextId += 1;
    emit();
  }
}

export function toggleTodoItem(id: number): void {
  items = toggleTodo(items, id);
  emit();
}

export function removeTodoItem(id: number): void {
  items = removeTodo(items, id);
  emit();
}

export function subscribeTodos(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useTodos(): Todo[] {
  return useSyncExternalStore(subscribeTodos, getTodos, getTodos);
}

export function resetTodosForTests(): void {
  items = [];
  nextId = 1;
  emit();
}
