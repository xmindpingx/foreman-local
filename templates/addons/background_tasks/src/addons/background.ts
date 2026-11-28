import { Platform } from 'react-native';
import * as TaskManager from 'expo-task-manager';
import * as BackgroundTask from 'expo-background-task';

export const CHECK_TASK = 'app-reminder-check';
export const CHECK_EVERY_MINUTES = 12 * 60;

// The app sets what the check does (for example, rolling over missed reminders) so this file
// does not depend on the database.
let onCheck: () => Promise<void> = async () => {};

export function setCheckHandler(handler: () => Promise<void>): void {
  onCheck = handler;
}

if (Platform.OS !== 'web' && !TaskManager.isTaskDefined(CHECK_TASK)) {
  TaskManager.defineTask(CHECK_TASK, async () => {
    await onCheck();
    return BackgroundTask.BackgroundTaskResult.Success;
  });
}

// Registers the check about twice a day. Native only; the web build skips it.
export async function registerBackgroundCheck(): Promise<boolean> {
  if (Platform.OS === 'web') return false;
  await BackgroundTask.registerTaskAsync(CHECK_TASK, { minimumInterval: CHECK_EVERY_MINUTES });
  return true;
}
