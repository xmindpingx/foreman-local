import * as BackgroundTask from 'expo-background-task';
import * as TaskManager from 'expo-task-manager';
import { Platform } from 'react-native';

import { ensureTodoDatabase } from '../db/database';
import { listTodos } from '../db/todo-sql';
import { notifyOpenHighPriority } from './notifications';

export const CHECK_TASK = 'dads-reminders-check';

// Background work is native only. The task reads the on-device list and reminds about open high-priority to-dos.
if (Platform.OS !== 'web') {
  TaskManager.defineTask(CHECK_TASK, async () => {
    try {
      const db = await ensureTodoDatabase();
      const todos = await listTodos(db);
      const open = todos.filter((t) => t.priority === 3 && !t.done).length;
      await notifyOpenHighPriority(open);
      return BackgroundTask.BackgroundTaskResult.Success;
    } catch {
      return BackgroundTask.BackgroundTaskResult.Failed;
    }
  });
}

// Asks the OS to run the check about every 12 hours. The OS decides the exact time.
export async function registerReminderCheck(): Promise<void> {
  if (Platform.OS === 'web') return;
  await BackgroundTask.registerTaskAsync(CHECK_TASK, { minimumInterval: 60 * 12 });
}
