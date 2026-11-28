import React, { useState } from 'react';
import { FlatList, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';

import { useTheme } from '../hooks/use-theme';
import { useHideCompleted } from '../state/settings';
import { addTodoItem, removeTodoItem, toggleTodoItem, useTodos, visibleTodos } from '../state/todos';

export default function TodoScreen() {
  const theme = useTheme();
  const todos = useTodos();
  const hideCompleted = useHideCompleted();
  const [draft, setDraft] = useState('');
  const shown = visibleTodos(todos, hideCompleted);

  const add = () => {
    addTodoItem(draft);
    setDraft('');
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
        <Pressable accessibilityRole="button" onPress={add} style={styles.button}>
          <Text style={styles.buttonText}>Add</Text>
        </Pressable>
      </View>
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
            <Text
              style={[
                styles.itemText,
                { color: theme.text },
                item.done && styles.done,
              ]}>
              {item.text}
            </Text>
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
  container: { flex: 1, padding: 24, gap: 16 },
  title: { fontSize: 28, fontWeight: '600' },
  row: { flexDirection: 'row', gap: 8, alignItems: 'center' },
  input: { flex: 1, borderWidth: 1, borderRadius: 8, padding: 10 },
  button: { paddingHorizontal: 14, paddingVertical: 10, borderRadius: 8, backgroundColor: '#2563eb' },
  buttonText: { color: '#ffffff', fontWeight: '600' },
  item: { flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 10 },
  toggle: { paddingHorizontal: 4 },
  itemText: { flex: 1, fontSize: 16 },
  done: { textDecorationLine: 'line-through', opacity: 0.5 },
});
