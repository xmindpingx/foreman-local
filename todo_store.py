# todo_store.py

class TodoStore:
    def __init__(s):
        s.todos = []

    def add_todo(s, title, description):
        s.todos.append({"title": title, "description": description})

    def remove_todo(s, index):
        del s.todos[index]

    def list_todos(s):
        return s.todos