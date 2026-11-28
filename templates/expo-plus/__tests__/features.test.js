import {
  addTodo,
  toggleTodo,
  removeTodo,
  visibleTodos,
  addTodoItem,
  toggleTodoItem,
  removeTodoItem,
  getTodos,
  resetTodosForTests,
} from '../src/state/todos';
import { setHideCompleted, getHideCompleted } from '../src/state/settings';

describe('to-do list logic', () => {
  beforeEach(() => resetTodosForTests());

  it('adds a trimmed to-do and ignores blank text', () => {
    const list = addTodo([], '  buy milk  ', 1);
    expect(list).toEqual([{ id: 1, text: 'buy milk', done: false }]);
    expect(addTodo(list, '   ', 2)).toBe(list);
  });

  it('toggles and removes by id without mutating the input', () => {
    const list = [{ id: 1, text: 'a', done: false }];
    const toggled = toggleTodo(list, 1);
    expect(toggled[0].done).toBe(true);
    expect(list[0].done).toBe(false);
    expect(removeTodo(toggled, 1)).toEqual([]);
  });

  it('hides completed to-dos only when asked', () => {
    const list = [
      { id: 1, text: 'a', done: true },
      { id: 2, text: 'b', done: false },
    ];
    expect(visibleTodos(list, false)).toHaveLength(2);
    expect(visibleTodos(list, true)).toEqual([{ id: 2, text: 'b', done: false }]);
  });

  it('the shared store adds, toggles and removes', () => {
    addTodoItem('first');
    addTodoItem('second');
    expect(getTodos().map((t) => t.text)).toEqual(['first', 'second']);
    toggleTodoItem(getTodos()[0].id);
    expect(getTodos()[0].done).toBe(true);
    removeTodoItem(getTodos()[1].id);
    expect(getTodos()).toHaveLength(1);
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
