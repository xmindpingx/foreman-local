import { Platform } from 'react-native';
import * as Sharing from 'expo-sharing';
import { backupFileName, restoreBackup, shareBackup, todoBackupFileName } from '../src/addons/backup';

jest.mock('expo-sharing', () => ({
  isAvailableAsync: jest.fn(async () => true),
  shareAsync: jest.fn(async () => undefined),
}));
jest.mock('expo-document-picker', () => ({
  getDocumentAsync: jest.fn(async () => ({ canceled: true, assets: null })),
}));

describe('backupFileName', () => {
  it('names the file with the date and time', () => {
    expect(backupFileName(new Date(2026, 10, 28, 9, 5, 7))).toBe('todos-2026-11-28-090507.db');
  });
});

describe('shareBackup', () => {
  it('opens the share sheet on native', async () => {
    expect(await shareBackup('file:///tmp/todos.db')).toBe(true);
    expect(Sharing.shareAsync).toHaveBeenCalledWith('file:///tmp/todos.db', expect.any(Object));
  });
  it('does nothing on the web build', async () => {
    jest.replaceProperty(Platform, 'OS', 'web');
    expect(await shareBackup('file:///tmp/todos.db')).toBe(false);
  });
});

describe('restoreBackup', () => {
  it('replaces the database only when a file was picked', async () => {
    const replace = jest.fn(async () => undefined);
    expect(await restoreBackup(null, replace)).toBe(false);
    expect(replace).not.toHaveBeenCalled();
    expect(await restoreBackup('file:///cache/todos.db', replace)).toBe(true);
    expect(replace).toHaveBeenCalledWith('file:///cache/todos.db');
  });
});

describe('todoBackupFileName', () => {
  it('uses the backup prefix from config', () => {
    expect(todoBackupFileName(new Date(2026, 10, 28, 9, 5, 7))).toBe('todos-2026-11-28-090507.db');
  });
});
