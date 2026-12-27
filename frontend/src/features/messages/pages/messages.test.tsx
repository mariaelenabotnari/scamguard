import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { API, renderApp } from '../../../test/render-app';

const detail = API['/groups/:id'];

describe('Overview', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows each message once, possible narratives first, with who posted it and when', async () => {
    renderApp('/');
    const cards = await screen.findAllByRole('article');
    expect(cards).toHaveLength(API['/groups'].length);
    const first = within(cards[0]);
    expect(first.getByText('Possible narrative: EU, NATO and the West')).toBeInTheDocument();
    const channels = within(first.getByRole('list')).getAllByRole('listitem');
    expect(channels.map((c) => c.textContent)).toEqual([
      'First@first_news',
      '+5 min@second_newsEdited copy',
      '+60 min@third_newsnot on your listSame text',
    ]);
    // Channels of other accounts can't be opened.
    expect(first.queryByRole('link', { name: '@third_news' })).toBeNull();
    expect(first.getByRole('link', { name: '@second_news' })).toHaveAttribute(
      'href',
      '/channels/ch-second-news',
    );
  });

  it('asks the server for the chosen period and channels', async () => {
    const { requests } = renderApp('/');
    await screen.findAllByRole('article');
    expect(requests).toContain('GET /groups?days=7');
    fireEvent.click(screen.getByRole('radio', { name: '30 days' }));
    fireEvent.click(screen.getByRole('button', { name: '@first_news' }));
    await waitFor(() => expect(requests).toContain('GET /groups?days=30&channels=ch-first-news'));
  });

  it('downloads new posts and says how many', async () => {
    renderApp('/', {
      'POST /collector/run': { status: 200, body: { messagesSaved: 3, errorMessage: null } },
    });
    fireEvent.click(await screen.findByRole('button', { name: /get new posts/i }));
    expect(await screen.findByText('3 new posts downloaded.')).toBeInTheDocument();
  });

  it('leads a new account to adding channels', async () => {
    renderApp('/', { 'GET /watchlist': { status: 200, body: [] } });
    expect(await screen.findByRole('link', { name: 'Add channels' })).toHaveAttribute(
      'href',
      '/channels',
    );
  });

  it('shows a server error with a way to try again', async () => {
    renderApp('/', {
      'GET /groups': { status: 500, body: { error: { code: 'X', message: 'Database is locked' } } },
    });
    expect(await screen.findByText('Database is locked')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
  });
});

describe('Shared messages', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('filters by narrative and by number of channels', async () => {
    const { requests } = renderApp('/messages');
    expect(await screen.findAllByRole('article')).toHaveLength(2);
    fireEvent.change(screen.getByLabelText('Number of channels'), { target: { value: '3' } });
    expect(screen.getAllByRole('article')).toHaveLength(1);

    await screen.findByRole('option', { name: 'EU, NATO and the West' });
    fireEvent.change(screen.getByLabelText('Which messages'), {
      target: { value: 'eu_nato_west' },
    });
    await waitFor(() =>
      expect(requests).toContain('GET /groups?narrative=eu_nato_west&flagged=true'),
    );
  });

  it('compares the posts of one message and marks the changed words', async () => {
    renderApp(`/messages/${detail.id}`);
    expect(await screen.findByRole('heading', { name: /3 channels within/i })).toBeInTheDocument();
    const marked = screen.getAllByText((_, el) => el?.tagName === 'MARK');
    expect(marked.map((m) => m.textContent?.trim())).toContain('URGENT!');
    expect(screen.getAllByRole('link', { name: /open in telegram/i })[0]).toHaveAttribute(
      'href',
      detail.posts[0].url,
    );
  });

  it('explains when a message is not available', async () => {
    renderApp('/messages/missing', {
      'GET /groups/missing': {
        status: 404,
        body: { error: { code: 'GROUP_NOT_FOUND', message: "This message group doesn't exist" } },
      },
    });
    expect(await screen.findByText(/doesn't exist/i)).toBeInTheDocument();
  });
});

describe('Alerts', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('lists alerts by level and dismisses one', async () => {
    const [alert] = API['/alerts'];
    const { requests } = renderApp('/alerts', {
      [`POST /alerts/${alert.id}/dismiss`]: { status: 204 },
    });
    fireEvent.click(await screen.findByRole('button', { name: /dismiss/i }));
    await waitFor(() => expect(requests).toContain(`POST /alerts/${alert.id}/dismiss`));
    await waitFor(() => expect(requests.filter((r) => r === 'GET /alerts')).toHaveLength(2));

    fireEvent.click(screen.getByRole('tab', { name: /low/i }));
    expect(screen.getByText('No alerts')).toBeInTheDocument();
  });
});
