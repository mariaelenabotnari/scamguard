import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { API, renderApp } from '../../../test/render-app';

const [channel] = API['/watchlist'];

describe('Channels', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows every channel with its risk and its repeated messages in the period', async () => {
    const { requests } = renderApp('/');
    const list = await screen.findByRole('list', { name: 'Your channels' });
    const rows = within(list).getAllByRole('listitem');
    expect(rows).toHaveLength(API['/watchlist'].length);
    expect(within(rows[0]).getByText(`Medium ${channel.risk.score}`)).toBeInTheDocument();
    expect(
      await within(rows[0]).findByRole('link', { name: /2 repeated messages/i }),
    ).toHaveAttribute('href', `/messages?days=7&channels=${channel.id}`);
    fireEvent.click(screen.getByRole('radio', { name: '30 days' }));
    await waitFor(() => expect(requests).toContain('GET /groups?days=30'));
  });

  it('suggests channels that post the same messages and adds one', async () => {
    const [suggestion] = API['/suggestions'].channels;
    const { requests } = renderApp('/suggestions', {
      'POST /watchlist': { status: 201, body: channel },
    });
    const list = await screen.findByRole('list', { name: 'Suggested channels' });
    expect(list).toHaveTextContent(`${suggestion.sharedCount} of the same messages as`);
    expect(within(list).getByRole('link', { name: suggestion.note ?? '' })).toHaveAttribute(
      'href',
      suggestion.sourceUrl,
    );
    fireEvent.click(
      within(list).getByRole('button', { name: `Add ${suggestion.handle} to your channels` }),
    );
    await waitFor(() => expect(requests).toContain('POST /watchlist'));
  });

  it('has suggestions on their own page, linked from the menu', async () => {
    renderApp('/');
    await screen.findByRole('list', { name: 'Your channels' });
    expect(screen.queryByRole('list', { name: 'Suggested channels' })).not.toBeInTheDocument();
    fireEvent.click(screen.getAllByRole('link', { name: 'Suggested channels' })[0]);
    expect(await screen.findByRole('list', { name: 'Suggested channels' })).toBeInTheDocument();
  });

  it('explains an empty suggestions page', async () => {
    renderApp('/suggestions', {
      'GET /suggestions': {
        status: 200,
        body: { ...API['/suggestions'], channels: [], downloading: false },
      },
    });
    expect(await screen.findByText('No suggestions for this period')).toBeInTheDocument();
  });

  it('downloads new posts and says how many', async () => {
    renderApp('/', {
      'POST /collector/run': { status: 200, body: { messagesSaved: 3, errorMessage: null } },
    });
    fireEvent.click(await screen.findByRole('button', { name: /get new posts/i }));
    expect(await screen.findByText('3 new posts downloaded.')).toBeInTheDocument();
  });

  it('tells a new account what to do', async () => {
    renderApp('/', { 'GET /watchlist': { status: 200, body: [] } });
    expect(await screen.findByText('No channels yet')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Add channel' })).toBeInTheDocument();
  });

  it.each(['/overview', '/channels', '/alerts'])('opens the start page for %s', async (path) => {
    renderApp(path);
    expect(await screen.findByRole('list', { name: 'Your channels' })).toBeInTheDocument();
  });

  it('adds a channel and shows the server message when that fails', async () => {
    renderApp('/', {
      'POST /watchlist': {
        status: 409,
        body: {
          error: { code: 'DUPLICATE_CHANNEL', message: '@first_news is already on your list.' },
        },
      },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add channel' }));
    fireEvent.change(screen.getByLabelText('Telegram channel'), {
      target: { value: '@first_news' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add' }));
    expect(await screen.findByText('@first_news is already on your list.')).toBeInTheDocument();
  });

  it('asks before removing a channel', async () => {
    const { requests } = renderApp('/', {
      [`DELETE /watchlist/${channel.id}`]: { status: 204 },
    });
    fireEvent.click(await screen.findByRole('button', { name: `Remove ${channel.handle}` }));
    expect(requests.some((r) => r.startsWith('DELETE'))).toBe(false);
    fireEvent.click(screen.getByRole('button', { name: 'Remove' }));
    await waitFor(() => expect(requests).toContain(`DELETE /watchlist/${channel.id}`));
  });

  it('shows where the score comes from and which channels post the same', async () => {
    const detail = API['/watchlist/ch-first-news'];
    renderApp('/channels/ch-first-news');
    expect(await screen.findByRole('heading', { name: detail.title })).toBeInTheDocument();
    expect(
      screen.getByRole('heading', {
        name: `Why the risk score is ${detail.risk.score} out of 100`,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText(`${detail.risk.points.narratives} of 50 points`)).toBeInTheDocument();
    expect(screen.getByText('It posts possible disinformation')).toBeInTheDocument();
    expect(screen.getByText('Posts the same messages as')).toBeInTheDocument();
    expect(screen.getAllByRole('article')).toHaveLength(detail.groups.length);
  });

  it('says why there are no points when no disinformation was found', async () => {
    const detail = API['/watchlist/ch-first-news'];
    renderApp('/channels/ch-first-news', {
      'GET /watchlist/ch-first-news': {
        status: 200,
        body: { ...detail, risk: { ...detail.risk, flaggedGroupsCount: 0 } },
      },
    });
    expect(await screen.findAllByText(/^No points: none of its messages/)).toHaveLength(2);
  });

  it('downloads an export as a file', async () => {
    const createUrl = vi.fn(() => 'blob:x');
    vi.stubGlobal(
      'URL',
      Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: vi.fn() }),
    );
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    const { requests } = renderApp('/', {
      'GET /export/download': { status: 200, body: [] },
    });
    fireEvent.click(await screen.findByRole('button', { name: 'Export' }));
    fireEvent.click(screen.getByRole('button', { name: 'Download' }));
    expect(await screen.findByText(/saved as scamguard_channels_/i)).toBeInTheDocument();
    expect(requests).toContain('GET /export/download?scope=channels&format=csv');
    expect(click).toHaveBeenCalledOnce();
    click.mockRestore();
  });
});
