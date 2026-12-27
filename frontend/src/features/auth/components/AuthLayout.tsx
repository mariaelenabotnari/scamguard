import React from 'react';
import { Link } from 'react-router-dom';
import { Card } from '../../../components/ui';

export interface AuthLayoutProps {
  title: string;
  error: string | null;
  footer: { text: string; linkLabel: string; to: string };
  children: React.ReactNode;
}

export function AuthLayout({ title, error, footer, children }: AuthLayoutProps) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-surface-canvas p-4">
      <div className="mb-7 flex items-center gap-2.5">
        <svg viewBox="0 0 64 44" fill="none" aria-hidden="true" className="h-8 w-11">
          <path d="M6 38L20 6L30 28L23 38H6Z" fill="#2D317A" />
          <path d="M25 38L39 6L58 38H45L39 24L32 38H25Z" fill="#474B9E" />
          <path d="M17 26L23 14L29 26H17Z" fill="#6C72C9" />
        </svg>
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

      <p className="mt-6 text-sm text-ink-secondary">
        {footer.text}{' '}
        <Link to={footer.to} className="font-semibold text-brand-700 hover:underline">
          {footer.linkLabel}
        </Link>
      </p>
    </main>
  );
}
