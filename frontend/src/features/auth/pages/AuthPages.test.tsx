import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../../../app/router';
import { sessionStore } from '../../../lib/api/session';
import { signInForTest, TEST_SESSION } from '../../../test/session';

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status });
}

function renderAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]}>
      <AppRoutes />
    </MemoryRouter>,
  );
}

function fill(label: RegExp, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

describe('Login and register', () => {
  const fetchMock = vi.fn<typeof fetch>();

  beforeEach(() => {
    sessionStore.set(null);
    fetchMock.mockReset();
    vi.stubGlobal('fetch', fetchMock);
  });
  afterEach(() => vi.unstubAllGlobals());

  it('starts with empty fields, sends the identifier, and opens the page asked for', async () => {
    renderAt('/channels'); // not logged in: sent to login first
    expect(screen.getByRole('heading', { name: 'Log in' })).toBeInTheDocument();
    expect(screen.getByLabelText(/email or username/i)).toHaveValue('');
    expect(screen.getByLabelText(/^password$/i)).toHaveValue('');

    fetchMock.mockResolvedValueOnce(json(200, TEST_SESSION));
    fill(/email or username/i, ' maria ');
    fill(/^password$/i, 'secret-123');
    fireEvent.click(screen.getByRole('button', { name: 'Log in' }));

    expect(await screen.findByRole('heading', { name: /^channels$/i })).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toMatch(/\/auth\/login$/);
    expect(JSON.parse(String(init?.body))).toEqual({
      identifier: 'maria',
      password: 'secret-123',
    });
  });

  it('shows the reason when login fails', async () => {
    fetchMock.mockResolvedValueOnce(
      json(401, {
        error: { code: 'INVALID_CREDENTIALS', message: 'Wrong email, username or password.' },
      }),
    );
    renderAt('/login');
    fill(/email or username/i, 'maria');
    fill(/^password$/i, 'nope');
    fireEvent.click(screen.getByRole('button', { name: 'Log in' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Wrong email, username or password.');
  });

  it('asks only for email, username and password, and checks them before sending', () => {
    renderAt('/register');
    expect(document.querySelectorAll('input')).toHaveLength(3);
    fill(/email/i, 'not-an-email');
    fill(/username/i, 'a b');
    fill(/^password$/i, 'short');
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }));

    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument();
    expect(screen.getByText('Use 3–30 letters, numbers or underscores.')).toBeInTheDocument();
    expect(screen.getByText('Use at least 8 characters.')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('puts "already taken" answers from the server next to their fields', async () => {
    fetchMock.mockResolvedValueOnce(
      json(409, {
        error: {
          code: 'ACCOUNT_EXISTS',
          message: 'taken',
          details: { fields: { username: 'This username is taken.' } },
        },
      }),
    );
    renderAt('/register');
    fill(/email/i, 'maria@example.com');
    fill(/username/i, 'maria');
    fill(/^password$/i, 'long-enough-1');
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }));
    expect(await screen.findByText('This username is taken.')).toBeInTheDocument();
    expect(screen.getByLabelText(/username/i)).toHaveAttribute('aria-invalid', 'true');
  });

  it('logs in right after registering', async () => {
    fetchMock.mockResolvedValueOnce(json(201, TEST_SESSION));
    renderAt('/register');
    fill(/email/i, 'maria@example.com');
    fill(/username/i, 'maria');
    fill(/^password$/i, 'long-enough-1');
    fireEvent.click(screen.getByRole('button', { name: 'Create account' }));
    expect(await screen.findByRole('heading', { name: /^overview$/i })).toBeInTheDocument();
  });

  it('goes back to login after logging out, and skips login when already in', async () => {
    signInForTest();
    fetchMock.mockResolvedValue(json(200, { status: 'logged_out' }));
    renderAt('/login');
    fireEvent.click(await screen.findByRole('button', { name: /user menu for maria/i }));
    fireEvent.click(screen.getByRole('menuitem', { name: /log out/i }));
    await waitFor(() =>
      expect(screen.getByRole('heading', { name: 'Log in' })).toBeInTheDocument(),
    );
    expect(sessionStore.get()).toBeNull();
  });

  it('renders the 404 page for unknown routes', () => {
    signInForTest();
    renderAt('/some-unknown-route-999');
    expect(screen.getByText('Page Not Found (404)')).toBeInTheDocument();
  });
});
