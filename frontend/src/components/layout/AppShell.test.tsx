import { fireEvent, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { API, renderApp } from '../../test/render-app';

describe('App shell', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows the pages, the number of open alerts and the account menu', async () => {
    renderApp('/');
    for (const name of [/overview/i, /shared messages/i, /^channels$/i]) {
      expect(screen.getByRole('link', { name })).toBeInTheDocument();
    }
    expect(await screen.findByRole('link', { name: /alerts\s*1/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /user menu for maria/i }));
    expect(screen.getByText('maria@example.com')).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /log out/i })).toBeInTheDocument();
  });

  it('shows no number when there are no alerts', async () => {
    const { requests } = renderApp('/', {
      'GET /meta/shell-summary': { status: 200, body: { unreadAlertsCount: 0 } },
    });
    await vi.waitFor(() => expect(requests).toContain('GET /meta/shell-summary'));
    expect(screen.getByRole('link', { name: /^alerts$/i })).toBeInTheDocument();
  });

  it('collapses the sidebar and opens the mobile menu', () => {
    renderApp('/');
    fireEvent.click(screen.getByRole('button', { name: /collapse sidebar/i }));
    expect(screen.getByRole('button', { name: /expand sidebar/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /open navigation menu/i }));
    expect(screen.getByRole('dialog', { name: /mobile navigation/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /close navigation drawer/i }));
    expect(screen.queryByRole('dialog', { name: /mobile navigation/i })).toBeNull();
  });

  it('searches from the top bar', async () => {
    const { requests } = renderApp('/');
    fireEvent.change(screen.getByLabelText(/search your channels/i), { target: { value: 'news' } });
    fireEvent.submit(screen.getByRole('search'));
    expect(await screen.findByRole('heading', { name: /results for “news”/i })).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: 'Channels' })).toBeInTheDocument();
    expect(requests).toContain('GET /search?q=news');
  });

  it('says when posts are being compared and when no model is installed', async () => {
    renderApp('/', {
      'GET /analysis/status': {
        status: 200,
        body: { ...API['/analysis/status'], state: 'running', stage: 'Comparing the wording' },
      },
    });
    expect(await screen.findByText(/comparing the wording…/i)).toBeInTheDocument();
  });

  it('warns when the server has no narrative model', async () => {
    renderApp('/', {
      'GET /analysis/status': {
        status: 200,
        body: { ...API['/analysis/status'], narrativeModelInstalled: false },
      },
    });
    expect(await screen.findByText(/no narrative model is installed/i)).toBeInTheDocument();
  });
});
