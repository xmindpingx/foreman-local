import { Tabs } from 'expo-router';
import React, { useEffect } from 'react';

import { useTheme } from '@/hooks/use-theme';
import { registerReminderCheck } from '@/services/background';

export default function RootLayout() {
  const theme = useTheme();

  // Importing the background module defines the check task. Registration is native only.
  useEffect(() => {
    registerReminderCheck().catch(() => {
      // Background refresh may be off in the OS settings. The app still works without it.
    });
  }, []);

  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: theme.text,
        tabBarInactiveTintColor: theme.textSecondary,
        tabBarStyle: { backgroundColor: theme.background },
      }}>
      <Tabs.Screen name="index" options={{ title: 'Home' }} />
      <Tabs.Screen name="todo" options={{ title: 'To-do' }} />
      <Tabs.Screen name="settings" options={{ title: 'Settings' }} />
    </Tabs>
  );
}
