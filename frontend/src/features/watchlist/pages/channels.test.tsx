import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { API, renderApp } from '../../../test/render-app';

const [channel] = API['/watchlist'];

describe('Channels', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows the risk score of every channel and why', async () => {
    renderApp('/channels');
    const list = await screen.findByRole('list', { name: 'Your channels' });
    const rows = within(list).getAllByRole('listitem');
    expect(rows).toHaveLength(API['/watchlist'].length);
    for (const [i, row] of rows.entries()) {
      expect(row).toHaveTextContent(API['/watchlist'][i].risk.summary);
    }
    expect(within(list).getAllByText(`Medium ${channel.risk.score}`).length).toBeGreaterThan(0);
  });

  it('adds a channel and shows the server message when that fails', async () => {
    renderApp('/channels', {
      'POST /watchlist': {
        status: 409,
        body: {
          error: { code: 'DUPLICATE_CHANNEL', message: '@first_news is already on your list.' },
        },
      },
    });
    fireEvent.change(screen.getByLabelText('Telegram channel'), {
      target: { value: '@first_news' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add channel' }));
    expect(await screen.findByText('@first_news is already on your list.')).toBeInTheDocument();
  });

  it('asks before removing a channel', async () => {
    const { requests } = renderApp('/channels', {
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
    expect(screen.getByText(`${detail.risk.points.narratives} of 50`)).toBeInTheDocument();
    expect(screen.getByText('Posts the same messages as')).toBeInTheDocument();
    expect(screen.getAllByRole('article')).toHaveLength(detail.groups.length);
  });

  it('downloads an export as a file', async () => {
    const createUrl = vi.fn(() => 'blob:x');
    vi.stubGlobal(
      'URL',
      Object.assign(URL, { createObjectURL: createUrl, revokeObjectURL: vi.fn() }),
    );
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
    const { requests } = renderApp('/channels', {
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
