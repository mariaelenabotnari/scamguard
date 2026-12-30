import type { AuthSessionDto, AuthUserDto } from '../../dtos/auth.dto';

const STORAGE_KEY = 'scamguard_user';
/** Earlier versions kept both tokens here. */
const OLD_STORAGE_KEY = 'scamguard_session';

type Listener = () => void;

export interface Session {
  /** Only in memory, so it is null after a reload until the refresh cookie renews it. */
  accessToken: string | null;
  user: AuthUserDto;
}

/**
 * The logged-in session, kept until the browser tab is closed.
 * A reload stays logged in; opening the site again starts at the register page.
 */
class SessionStore {
  private current: Session | null = SessionStore.read();
  private readonly listeners = new Set<Listener>();

  private static read(): Session | null {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      const user = raw ? (JSON.parse(raw) as AuthUserDto) : null;
      return user?.id && user.username ? { accessToken: null, user } : null;
    } catch {
      return null;
    }
  }

  get = (): Session | null => this.current;

  set(session: AuthSessionDto | null): void {
    this.current = session;
    try {
      if (session) {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session.user));
      } else {
        sessionStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      // Storage can be blocked; the session then lasts until the page is closed.
    }
    this.notify();
  }

  /** What a page reload does: the user is remembered, the access token is not. */
  reload(): void {
    this.current = SessionStore.read();
    this.notify();
  }

  subscribe = (listener: Listener): (() => void) => {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  };

  private notify(): void {
    this.listeners.forEach((listener) => listener());
  }
}

try {
  localStorage.removeItem(OLD_STORAGE_KEY);
  sessionStorage.removeItem(OLD_STORAGE_KEY);
} catch {
  // Storage can be blocked.
}

export const sessionStore = new SessionStore();
