import { render, screen, waitFor } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { App } from './App';
import { signInForTest } from './test/session';

describe('App', () => {
  it('renders ScamGuard shell and navigation', async () => {
    signInForTest();
    render(<App />);
    await waitFor(() => {
      expect(screen.getByText('ScamGuard')).toBeInTheDocument();
    });
    expect(screen.getByRole('navigation', { name: /main navigation/i })).toBeInTheDocument();
  });
});
