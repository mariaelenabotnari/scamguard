import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it, vi } from 'vitest';
import type { WatchlistChannelDto } from '../../../dtos/channel.dto';
import type { ClusterSummaryDto } from '../../../dtos/cluster.dto';
import type { IChannelService } from '../../../services/channel.service';
import type { IClusterService } from '../../../services/cluster.service';
import { DEFAULT_CLUSTER_DETAIL, MOCK_CLUSTERS } from '../../../mocks/cluster.mock';
import { MOCK_WATCHLIST_CHANNELS } from '../../../mocks/channel.mock';
import { DashboardPage } from './DashboardPage';

function makeChannelService(initial: readonly WatchlistChannelDto[]): IChannelService {
  let store = [...initial];
  return {
    getWatchlist: () => Promise.resolve([...store]),
    addWatchlistChannel: vi.fn((input) => {
      const handle = input.handleOrUrl.startsWith('@')
        ? input.handleOrUrl
        : `@${input.handleOrUrl}`;
      const added = { ...MOCK_WATCHLIST_CHANNELS[0], id: `ch-${handle.slice(1)}`, handle };
      store = [added, ...store];
      return Promise.resolve(added);
    }),
    removeWatchlistChannel: vi.fn((id: string) => {
      store = store.filter((c) => c.id !== id);
      return Promise.resolve();
    }),
    toggleWatchlistStatus: vi.fn(),
    getChannelDetail: vi.fn(),
    resetUserWatchlist: vi.fn(),
  } as unknown as IChannelService;
}

function makeClusterService(clusters: readonly ClusterSummaryDto[]): IClusterService {
  return {
    getClusters: vi.fn(() => Promise.resolve(clusters)),
    getClusterDetail: vi.fn(),
    getNarrativeCategories: () => [],
    refreshFromTelegram: vi.fn(() => Promise.resolve()),
  };
}

function renderPage(channels: IChannelService, clusters: IClusterService) {
  return render(
    <MemoryRouter>
      <DashboardPage channelsService={channels} clustersService={clusters} />
    </MemoryRouter>,
  );
}

describe('DashboardPage (follow channels, pick a period, see flagged messages)', () => {
  it('shows the three steps and the flagged messages with every channel that posted them', async () => {
    const clusters = makeClusterService(MOCK_CLUSTERS);
    renderPage(makeChannelService(MOCK_WATCHLIST_CHANNELS), clusters);

    expect(screen.getByRole('heading', { name: /^overview$/i })).toBeInTheDocument();
    expect(screen.getByText('Channels to follow')).toBeInTheDocument();
    expect(screen.getByText('Look back')).toBeInTheDocument();

    const first = MOCK_CLUSTERS[0];
    expect(await screen.findByText(`“${first.representativeSnippet}”`)).toBeInTheDocument();
    const rows = screen.getAllByText(first.participants[0].handle);
    expect(rows.length).toBeGreaterThan(0);
    expect(screen.getAllByRole('link', { name: /full comparison/i }).length).toBe(
      MOCK_CLUSTERS.length,
    );
  });

  it('labels each channel by how closely it matches and expands to show its wording', async () => {
    const clusters = makeClusterService(MOCK_CLUSTERS);
    (clusters.getClusterDetail as ReturnType<typeof vi.fn>).mockResolvedValue(
      DEFAULT_CLUSTER_DETAIL,
    );
    renderPage(makeChannelService(MOCK_WATCHLIST_CHANNELS), clusters);

    expect((await screen.findAllByText('First post')).length).toBeGreaterThan(0);

    fireEvent.click(screen.getAllByRole('button', { name: /show each channel's wording/i })[0]);
    expect(await screen.findByText(/words differ from the first post/i)).toBeInTheDocument();
    expect(clusters.getClusterDetail).toHaveBeenCalledWith(MOCK_CLUSTERS[0].id);
    expect(screen.getAllByRole('link', { name: /open in telegram/i }).length).toBeGreaterThan(0);
  });

  it('re-queries with the chosen period', async () => {
    const clusters = makeClusterService(MOCK_CLUSTERS);
    renderPage(makeChannelService(MOCK_WATCHLIST_CHANNELS), clusters);
    await screen.findAllByRole('link', { name: /full comparison/i });

    fireEvent.click(screen.getByRole('radio', { name: '30 days' }));

    await waitFor(() => {
      expect(clusters.getClusters).toHaveBeenLastCalledWith(expect.objectContaining({ days: 30 }));
    });
  });

  it('asks for channels first when the list is empty', async () => {
    const clusters = makeClusterService(MOCK_CLUSTERS);
    renderPage(makeChannelService([]), clusters);

    expect(await screen.findByText('No channels yet')).toBeInTheDocument();
    expect(clusters.getClusters).not.toHaveBeenCalled();
  });

  it('says nothing was flagged when there are no matches', async () => {
    renderPage(makeChannelService(MOCK_WATCHLIST_CHANNELS), makeClusterService([]));
    expect(await screen.findByText('Nothing flagged')).toBeInTheDocument();
  });

  it('rejects an invalid handle and adds a valid one', async () => {
    const channels = makeChannelService(MOCK_WATCHLIST_CHANNELS);
    renderPage(channels, makeClusterService(MOCK_CLUSTERS));
    const input = await screen.findByLabelText(/add a telegram channel/i);

    fireEvent.change(input, { target: { value: 'nope' } });
    fireEvent.click(screen.getByRole('button', { name: /^add$/i }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/@channel_name/i);

    fireEvent.change(input, { target: { value: '@fresh_channel' } });
    fireEvent.click(screen.getByRole('button', { name: /^add$/i }));
    const list = await screen.findByRole('list', { name: /followed channels/i });
    await waitFor(() => expect(within(list).getByText('@fresh_channel')).toBeInTheDocument());
  });

  it('stops following a channel from its chip', async () => {
    const channels = makeChannelService(MOCK_WATCHLIST_CHANNELS);
    renderPage(channels, makeClusterService(MOCK_CLUSTERS));
    const handle = MOCK_WATCHLIST_CHANNELS[0].handle;

    fireEvent.click(await screen.findByRole('button', { name: `Stop following ${handle}` }));
    await waitFor(() =>
      expect(screen.queryByRole('button', { name: `Stop following ${handle}` })).toBeNull(),
    );
    expect(channels.removeWatchlistChannel).toHaveBeenCalledWith(MOCK_WATCHLIST_CHANNELS[0].id);
  });
});
