import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AppRoutes } from '../../../app/router';
import { AuthService } from '../../../services/auth.service';
import { LoginPage } from './LoginPage';
import { RegisterPage } from './RegisterPage';

describe('Auth pages and 404', () => {
  it('validates login and researcher self-registration forms', async () => {
    const authService = new AuthService();
    const { unmount } = render(
      <MemoryRouter initialEntries={['/login']}>
        <LoginPage service={authService} />
      </MemoryRouter>,
    );

    const emailInput = screen.getByLabelText(/Work or Newsroom Email/i);
    fireEvent.change(emailInput, { target: { value: 'invalid-email' } });
    fireEvent.click(screen.getByRole('button', { name: /sign in/i }));

    await waitFor(() => {
      expect(screen.getByText(/Enter a valid email address/i)).toBeInTheDocument();
    });
    unmount();

    render(
      <MemoryRouter initialEntries={['/register']}>
        <RegisterPage service={authService} />
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole('button', { name: /register journalist account/i }));

    await waitFor(() => {
      expect(
        screen.getByText(/Full name is required for researcher registration/i),
      ).toBeInTheDocument();
    });
  });

  it('completes registration, 6-digit email verification, and starts with clean profile', async () => {
    const authService = new AuthService();
    render(
      <MemoryRouter initialEntries={['/register']}>
        <RegisterPage service={authService} />
      </MemoryRouter>,
    );

    fireEvent.change(screen.getByLabelText(/Full Name/i), {
      target: { value: 'Alexandru Moraru' },
    });
    fireEvent.change(screen.getByLabelText(/Username/i), {
      target: { value: 'alex_investigates' },
    });
    fireEvent.change(screen.getByLabelText(/Newsroom or Academic Email/i), {
      target: { value: 'alex@news.md' },
    });
    fireEvent.change(screen.getByLabelText(/Password/i), {
      target: { value: 'securePassword2026' },
    });

    fireEvent.click(screen.getByRole('button', { name: /register journalist account/i }));

    await waitFor(() => {
      expect(screen.getByText(/Verify Your Email/i)).toBeInTheDocument();
      expect(screen.getByText(/Demo Verification Code/i)).toBeInTheDocument();
    });

    const codeInput = screen.getByLabelText(/6-Digit Verification Code/i);
    fireEvent.change(codeInput, { target: { value: '123456' } });
    fireEvent.click(screen.getByRole('button', { name: /verify & start investigation/i }));

    await waitFor(() => {
      expect(authService.isCleanProfile()).toBe(true);
    });
  });

  it('renders 403 UnauthorizedPage and 404 NotFoundPage for unknown routes', () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={['/unauthorized']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(screen.getByText('Insufficient Role Permissions (403)')).toBeInTheDocument();
    unmount();

    render(
      <MemoryRouter initialEntries={['/some-unknown-route-999']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    expect(screen.getByText('Page Not Found (404)')).toBeInTheDocument();
  });
});
