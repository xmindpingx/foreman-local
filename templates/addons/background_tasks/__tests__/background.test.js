import { Platform } from 'react-native';
import * as BackgroundTask from 'expo-background-task';
import { CHECK_EVERY_MINUTES, CHECK_TASK, registerBackgroundCheck } from '../src/addons/background';

jest.mock('expo-task-manager', () => ({
  isTaskDefined: jest.fn(() => false),
  defineTask: jest.fn(),
}));
jest.mock('expo-background-task', () => ({
  registerTaskAsync: jest.fn(async () => undefined),
  BackgroundTaskResult: { Success: 1, Failed: 2 },
}));

const registerMock = BackgroundTask.registerTaskAsync ;

describe('registerBackgroundCheck', () => {
  beforeEach(() => jest.clearAllMocks());

  it('registers the check every 12 hours on native', async () => {
    expect(await registerBackgroundCheck()).toBe(true);
    expect(registerMock).toHaveBeenCalledWith(CHECK_TASK, { minimumInterval: CHECK_EVERY_MINUTES });
    expect(CHECK_EVERY_MINUTES).toBe(720);
  });

  it('registers nothing on the web build', async () => {
    jest.replaceProperty(Platform, 'OS', 'web');
    expect(await registerBackgroundCheck()).toBe(false);
    expect(registerMock).not.toHaveBeenCalled();
  });
});
