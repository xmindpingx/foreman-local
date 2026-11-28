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
