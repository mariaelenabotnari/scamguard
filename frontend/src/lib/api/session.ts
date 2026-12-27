import type { AuthSessionDto } from '../../dtos/auth.dto';

const STORAGE_KEY = 'scamguard_session';

type Listener = () => void;

/** The logged-in session, kept in localStorage so a reload or a second tab stays logged in. */
class SessionStore {
  private current: AuthSessionDto | null = SessionStore.read();
  private readonly listeners = new Set<Listener>();

  constructor() {
    window.addEventListener('storage', (event) => {
      if (event.key === STORAGE_KEY || event.key === null) {
        this.current = SessionStore.read();
        this.notify();
      }
    });
  }

  private static read(): AuthSessionDto | null {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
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
        localStorage.setItem(STORAGE_KEY, JSON.stringify(session));
      } else {
        localStorage.removeItem(STORAGE_KEY);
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

export const sessionStore = new SessionStore();
