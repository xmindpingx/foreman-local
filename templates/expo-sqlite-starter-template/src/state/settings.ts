import { useSyncExternalStore } from 'react';

// Settings live in memory only. No login, no server, no database.
let hideCompleted = false;
const listeners = new Set<() => void>();

function emit() {
  listeners.forEach((l) => l());
}

export function getHideCompleted(): boolean {
  return hideCompleted;
}

export function setHideCompleted(value: boolean): void {
  hideCompleted = value;
  emit();
}

export function subscribeSettings(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useHideCompleted(): boolean {
  return useSyncExternalStore(subscribeSettings, getHideCompleted, getHideCompleted);
}
