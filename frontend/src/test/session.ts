import type { AuthSessionDto } from '../dtos/auth.dto';
import { sessionStore } from '../lib/api/session';

export const TEST_SESSION: AuthSessionDto = {
  accessToken: 'access-1',
  refreshToken: 'refresh-1',
  user: {
    id: 'usr-1',
    email: 'maria@example.com',
    username: 'maria',
    createdAt: '2026-12-01T10:00:00Z',
  },
};

export function signInForTest(): void {
  sessionStore.set(TEST_SESSION);
}
