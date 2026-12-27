import type { AuthSessionDto } from '../../dtos/auth.dto';

const STORAGE_KEY = 'scamguard_session';

type Listener = () => void;

/**
 * The logged-in session, kept until the browser tab is closed.
 * A reload stays logged in; opening the site again starts at the register page.
 */
class SessionStore {
  private current: AuthSessionDto | null = SessionStore.read();
  private readonly listeners = new Set<Listener>();

  private static read(): AuthSessionDto | null {
    try {
      const raw = sessionStorage.getItem(STORAGE_KEY);
      const parsed = raw ? (JSON.parse(raw) as AuthSessionDto) : null;
      return parsed?.accessToken && parsed.refreshToken && parsed.user ? parsed : null;
    } catch {
      return null;
    }
  }

  get = (): AuthSessionDto | null => this.current;

  set(session: AuthSessionDto | null): void {
    this.current = session;
    try {
      if (session) {
        sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session));
      } else {
        sessionStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      // Storage can be blocked; the session then lasts until the page is closed.
    }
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
  localStorage.removeItem(STORAGE_KEY); // Earlier versions stayed logged in from here.
} catch {
  // Storage can be blocked.
}

export const sessionStore = new SessionStore();
