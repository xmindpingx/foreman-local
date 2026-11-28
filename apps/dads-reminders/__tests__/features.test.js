import {
  addTodo,
  toggleTodo,
  removeTodo,
  visibleTodos,
  highPriorityOpen,
  nextPriority,
} from '../src/state/todo-list';
import { setHideCompleted, getHideCompleted } from '../src/state/settings';

describe('to-do list logic', () => {
  it('adds a trimmed to-do and ignores blank text', () => {
    const list = addTodo([], '  buy milk  ', 1);
    expect(list).toEqual([{ id: 1, text: 'buy milk', done: false, priority: 2 }]);
    expect(addTodo(list, '   ', 2)).toBe(list);
  });

  it('toggles and removes by id without mutating the input', () => {
    const list = [{ id: 1, text: 'a', done: false, priority: 2 }];
    const toggled = toggleTodo(list, 1);
    expect(toggled[0].done).toBe(true);
    expect(list[0].done).toBe(false);
    expect(removeTodo(toggled, 1)).toEqual([]);
  });

  it('hides completed to-dos only when asked', () => {
    const list = [
      { id: 1, text: 'a', done: true, priority: 2 },
      { id: 2, text: 'b', done: false, priority: 2 },
    ];
    expect(visibleTodos(list, false)).toHaveLength(2);
    expect(visibleTodos(list, true)).toEqual([{ id: 2, text: 'b', done: false, priority: 2 }]);
  });

  it('cycles priority Low, Normal, High, then Low', () => {
    expect(nextPriority(1)).toBe(2);
    expect(nextPriority(2)).toBe(3);
    expect(nextPriority(3)).toBe(1);
  });

  it('shows only open high-priority to-dos on the home screen', () => {
    const list = [
      { id: 1, text: 'urgent', done: false, priority: 3 },
      { id: 2, text: 'done urgent', done: true, priority: 3 },
      { id: 3, text: 'normal', done: false, priority: 2 },
    ];
    expect(highPriorityOpen(list).map((t) => t.text)).toEqual(['urgent']);
  });
});

describe('settings logic', () => {
  it('stores the hide-completed choice in memory', () => {
    setHideCompleted(true);
    expect(getHideCompleted()).toBe(true);
    setHideCompleted(false);
    expect(getHideCompleted()).toBe(false);
  });
});
