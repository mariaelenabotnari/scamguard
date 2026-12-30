import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Card, Logo } from '../../../components/ui';

export interface AuthLayoutProps {
  title: string;
  error: string | null;
  footer?: { text: string; linkLabel: string; to: string };
  children: React.ReactNode;
}

export function AuthLayout({ title, error, footer, children }: AuthLayoutProps) {
  // Remembers the page that was asked for while switching between register and login.
  const { state } = useLocation() as { state: unknown };
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-surface-canvas p-4">
      <div className="mb-7 flex items-center gap-2.5">
        <Logo />
        <span className="text-xl font-extrabold tracking-tight text-ink-primary">ScamGuard</span>
      </div>

      <Card padding="lg" className="w-full max-w-sm">
        <h1 className="mb-6 text-xl font-bold tracking-tight">{title}</h1>
        {error ? (
          <p
            role="alert"
            className="mb-4 rounded-badge bg-status-dangerBg px-3.5 py-2.5 text-xs font-semibold text-status-dangerText"
          >
            {error}
          </p>
        ) : null}
        {children}
      </Card>

      {footer ? (
        <p className="mt-6 text-sm text-ink-secondary">
          {footer.text}{' '}
          <Link
            to={footer.to}
            state={state}
            className="font-semibold text-brand-700 hover:underline"
          >
            {footer.linkLabel}
          </Link>
        </p>
      ) : null}
    </main>
  );
}
