import React from 'react';
import { StyleSheet, Switch, Text, View } from 'react-native';

import { useTheme } from '../hooks/use-theme';
import { setHideCompleted, useHideCompleted } from '../state/settings';

export default function SettingsScreen() {
  const theme = useTheme();
  const hideCompleted = useHideCompleted();

  return (
    <View style={[styles.container, { backgroundColor: theme.background }]}>
      <Text style={[styles.title, { color: theme.text }]}>Settings</Text>
      <View style={styles.row}>
        <Text style={[styles.label, { color: theme.text }]}>Hide completed to-dos</Text>
        <Switch
          value={hideCompleted}
          onValueChange={setHideCompleted}
          accessibilityLabel="Hide completed to-dos"
        />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, padding: 24, gap: 16 },
  title: { fontSize: 28, fontWeight: '600' },
  row: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  label: { fontSize: 16 },
});
