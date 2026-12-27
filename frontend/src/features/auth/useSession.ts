import { useSyncExternalStore } from 'react';
import type { AuthUserDto } from '../../dtos/auth.dto';
import { sessionStore } from '../../lib/api/session';

export function useCurrentUser(): AuthUserDto | null {
  return useSyncExternalStore(sessionStore.subscribe, sessionStore.get)?.user ?? null;
}
