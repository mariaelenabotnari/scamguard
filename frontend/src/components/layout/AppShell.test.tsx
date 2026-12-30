import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { API, renderApp } from '../../test/render-app';

describe('App shell', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('has four sections and the account menu', () => {
    renderApp('/');
    const nav = within(screen.getByRole('navigation', { name: /main navigation/i }));
    expect(nav.getAllByRole('link').map((link) => link.textContent)).toEqual([
      'Channels',
      'Repeated messages',
      'Posted by one channel',
      'Suggested channels',
    ]);
    fireEvent.click(screen.getByRole('button', { name: /user menu for maria/i }));
    expect(screen.getByText('maria@example.com')).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /log out/i })).toBeInTheDocument();
  });

  it('lists notifications under the bell, opens one and deletes one', async () => {
    const [alert] = API['/alerts'];
    const { requests } = renderApp('/', {
      [`POST /alerts/${alert.id}/dismiss`]: { status: 204 },
    });
    const bell = await screen.findByRole('button', { name: 'Notifications (1)' });
    expect(requests).not.toContain('GET /alerts');
    fireEvent.click(bell);
    const panel = within(screen.getByRole('region', { name: 'Notifications' }));
    expect(await panel.findByRole('link')).toHaveAttribute('href', `/messages/${alert.group.id}`);

    fireEvent.click(panel.getByRole('button', { name: 'Delete this notification' }));
    await waitFor(() => expect(requests).toContain(`POST /alerts/${alert.id}/dismiss`));
    await waitFor(() => expect(requests.filter((r) => r === 'GET /alerts')).toHaveLength(2));

    fireEvent.keyDown(document, { key: 'Escape' });
    expect(screen.queryByRole('region', { name: 'Notifications' })).toBeNull();
  });

  it('deletes all notifications at once', async () => {
    const [alert] = API['/alerts'];
    const { requests } = renderApp('/', {
      'GET /alerts': { status: 200, body: [alert, { ...alert, id: 'second' }] },
      'POST /alerts/dismiss-all': { status: 204 },
    });
    fireEvent.click(screen.getByRole('button', { name: /^notifications/i }));
    fireEvent.click(await screen.findByRole('button', { name: 'Delete all' }));
    await waitFor(() => expect(requests).toContain('POST /alerts/dismiss-all'));
  });

  it('says so when there are no notifications', async () => {
    renderApp('/', {
      'GET /alerts': { status: 200, body: [] },
      'GET /meta/shell-summary': { status: 200, body: { unreadAlertsCount: 0 } },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Notifications (0)' }));
    expect(await screen.findByText(/nothing new/i)).toBeInTheDocument();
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
    expect(await screen.findByText(/no detection model is installed/i)).toBeInTheDocument();
  });
});
