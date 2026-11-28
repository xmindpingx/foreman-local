import React from 'react';
import { FlatList, StyleSheet, Text, View } from 'react-native';

import { useTheme } from '../hooks/use-theme';
import { highPriorityOpen, useTodos } from '../state/todos';

// Home: the open high-priority to-dos, so the most important work is at the top.
export default function HomeScreen() {
  const theme = useTheme();
  const todos = useTodos();
  const focus = highPriorityOpen(todos);
  const openCount = todos.filter((t) => !t.done).length;

  return (
    <View style={[styles.container, { backgroundColor: theme.background }]}>
      <Text style={[styles.title, { color: theme.text }]}>Focus</Text>
      <Text style={{ color: theme.textSecondary }}>
        {openCount} open to-do{openCount === 1 ? '' : 's'}
      </Text>
      <Text style={[styles.heading, { color: theme.text }]}>High priority</Text>
      <FlatList
        data={focus}
        keyExtractor={(item) => String(item.id)}
        ListEmptyComponent={
          <Text style={{ color: theme.textSecondary }}>No high-priority to-dos open. Mark one High in the To-do tab.</Text>
        }
        renderItem={({ item }) => (
          <View style={styles.item}>
            <Text style={[styles.itemText, { color: theme.text }]}>{item.text}</Text>
          </View>
        )}
      />
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 24, gap: 12 },
  title: { fontSize: 28, fontWeight: '600' },
  heading: { fontSize: 18, fontWeight: '600', marginTop: 8 },
  item: { paddingVertical: 10 },
  itemText: { fontSize: 16 },
});
