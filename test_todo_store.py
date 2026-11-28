import unittest
from todo_store import TodoStore

class TestTodoStore(unittest.TestCase):
    def setUp(self):
        self.store = TodoStore()

    def test_initial_state(self):
        self.assertEqual(len(self.store.todos), 0)

if __name__ == '__main__':
    unittest.main()