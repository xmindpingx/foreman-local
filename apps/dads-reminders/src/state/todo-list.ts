export type Priority = 1 | 2 | 3;
export type Todo = { id: number; text: string; done: boolean; priority: Priority };

export const PRIORITY_LABEL: Record<Priority, string> = { 1: 'Low', 2: 'Normal', 3: 'High' };

// Pure list operations. They return new arrays and never mutate their input.
export function addTodo(list: Todo[], text: string, id: number, priority: Priority = 2): Todo[] {
  const clean = text.trim();
  if (!clean) return list;
  return [...list, { id, text: clean, done: false, priority }];
}

export function toggleTodo(list: Todo[], id: number): Todo[] {
  return list.map((t) => (t.id === id ? { ...t, done: !t.done } : t));
}

export function removeTodo(list: Todo[], id: number): Todo[] {
  return list.filter((t) => t.id !== id);
}

// Low -> Normal -> High -> Low.
export function nextPriority(p: Priority): Priority {
  return p === 1 ? 2 : p === 2 ? 3 : 1;
}

export function visibleTodos(list: Todo[], hideCompleted: boolean): Todo[] {
  return hideCompleted ? list.filter((t) => !t.done) : list;
}

// Open high-priority to-dos, the ones the home screen puts first.
export function highPriorityOpen(list: Todo[]): Todo[] {
  return list.filter((t) => t.priority === 3 && !t.done);
}
