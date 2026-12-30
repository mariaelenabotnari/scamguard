import { useMemo, useSyncExternalStore } from 'react';
import { parsePeriod, type Period } from './period';

const STORAGE_KEY = 'scamguard_period';

const listeners = new Set<() => void>();
/** Used when the browser blocks storage; the choice then lasts until a reload. */
let unsaved: string | null = null;

function read(): string | null {
  try {
    return unsaved ?? localStorage.getItem(STORAGE_KEY);
  } catch {
    return unsaved;
  }
}

function save(period: Period): void {
  const value = JSON.stringify(period);
  try {
    localStorage.setItem(STORAGE_KEY, value);
    unsaved = null;
  } catch {
    unsaved = value;
  }
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener('storage', listener); // changed in another tab
  return () => {
    listeners.delete(listener);
    window.removeEventListener('storage', listener);
  };
}

/** The chosen period. Every page shares it, and it is remembered in this browser. */
export function usePeriod(): [Period, (period: Period) => void] {
  const saved = useSyncExternalStore(subscribe, read);
  return [useMemo(() => parsePeriod(saved), [saved]), save];
}
