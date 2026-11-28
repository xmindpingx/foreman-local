import React, { useState } from 'react';
import { FlatList, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { useTheme } from '../hooks/use-theme';
import { addTaskToCalendar } from '../services/calendar';
import { scheduleHighPriorityReminder } from '../services/notifications';
import { useHideCompleted } from '../state/settings';
import {
  addTodoItem,
  cyclePriorityItem,
  nextPriority,
  PRIORITY_LABEL,
  removeTodoItem,
  searchTodoItems,
  toggleTodoItem,
  useTodos,
  visibleTodos,
  Priority,
} from '../state/todos';

export default function TodoScreen() {
  const theme = useTheme();
  const todos = useTodos();
  const hideCompleted = useHideCompleted();
  const [draft, setDraft] = useState('');
  const [priority, setPriority] = useState<Priority>(2);
  const [search, setSearch] = useState('');
  const shown = visibleTodos(todos, hideCompleted);

  const add = async () => {
    const text = draft.trim();
    await addTodoItem(draft, priority);
    setDraft('');
    if (priority === 3 && text) {
      // High priority: daily 9:00 reminder, and a calendar event tomorrow at 9:00. Both are native only.
      scheduleHighPriorityReminder(text).catch(() => {});
      const tomorrow = new Date();
      tomorrow.setDate(tomorrow.getDate() + 1);
      tomorrow.setHours(9, 0, 0, 0);
      addTaskToCalendar(text, tomorrow).catch(() => {});
    }
  };

  const onSearch = (text: string) => {
    setSearch(text);
    searchTodoItems(text);
  };

  return (
    <View style={[styles.container, { backgroundColor: theme.background }]}>
      <Text style={[styles.title, { color: theme.text }]}>To-do</Text>
      <View style={styles.row}>
        <TextInput
          style={[styles.input, { color: theme.text, borderColor: theme.textSecondary }]}
          value={draft}
          onChangeText={setDraft}
          placeholder="New to-do"
          placeholderTextColor={theme.textSecondary}
          onSubmitEditing={add}
          returnKeyType="done"
        />
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`Priority ${PRIORITY_LABEL[priority]}, tap to change`}
          onPress={() => setPriority(nextPriority(priority))}
          style={styles.chip}>
          <Text style={{ color: theme.text }}>{PRIORITY_LABEL[priority]}</Text>
        </Pressable>
        <Pressable accessibilityRole="button" onPress={add} style={styles.button}>
          <Text style={styles.buttonText}>Add</Text>
        </Pressable>
      </View>
      <TextInput
        style={[styles.input, { color: theme.text, borderColor: theme.textSecondary }]}
        value={search}
        onChangeText={onSearch}
        placeholder="Search to-dos"
        placeholderTextColor={theme.textSecondary}
        accessibilityLabel="Search to-dos"
      />
      <FlatList
        data={shown}
        keyExtractor={(item) => String(item.id)}
        ListEmptyComponent={<Text style={{ color: theme.textSecondary }}>Nothing to do yet.</Text>}
        renderItem={({ item }) => (
          <View style={styles.item}>
            <Pressable
              accessibilityRole="checkbox"
              accessibilityState={{ checked: item.done }}
              onPress={() => toggleTodoItem(item.id)}
              style={styles.toggle}>
              <Text style={{ color: theme.text }}>{item.done ? '☑' : '☐'}</Text>
            </Pressable>
            <Text style={[styles.itemText, { color: theme.text }, item.done && styles.done]}>{item.text}</Text>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`Change priority of ${item.text}`}
              onPress={() => cyclePriorityItem(item.id, nextPriority(item.priority))}
              style={styles.chip}>
              <Text style={{ color: item.priority === 3 ? '#dc2626' : theme.textSecondary }}>
                {PRIORITY_LABEL[item.priority]}
              </Text>
            </Pressable>
            <Pressable
              accessibilityRole="button"
              accessibilityLabel={`Delete ${item.text}`}
              onPress={() => removeTodoItem(item.id)}>
              <Text style={{ color: theme.textSecondary }}>Delete</Text>
            </Pressable>
          </View>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 24, gap: 12 },
  title: { fontSize: 28, fontWeight: '600' },
  row: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  input: { flex: 1, borderWidth: 1, borderRadius: 8, padding: 10 },
  chip: { paddingHorizontal: 10, paddingVertical: 8 },
  button: { paddingHorizontal: 14, paddingVertical: 10, borderRadius: 8, backgroundColor: '#2563eb' },
  buttonText: { color: '#ffffff', fontWeight: '600' },
  item: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10 },
  toggle: { paddingHorizontal: 4 },
  itemText: { flex: 1, fontSize: 16 },
  done: { textDecorationLine: 'line-through', opacity: 0.5 },
});
