import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { API, renderApp } from '../../../test/render-app';

const recorded = API['/single-posts'];
const [post] = recorded.posts;
const reply = (changes: object) => ({
  'GET /single-posts': { status: 200, body: { ...recorded, ...changes } },
});

describe('Posted by one channel', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('starts with the possible disinformation of all collected channels', async () => {
    const { requests } = renderApp('/single-posts');
    const card = within((await screen.findAllByRole('article'))[0]);
    expect(card.getByText(post.text)).toBeInTheDocument();
    expect(card.getByText('Possible disinformation: EU, NATO and the West')).toBeInTheDocument();
    expect(card.getByRole('link', { name: post.handle })).toHaveAttribute(
      'href',
      `/channels/${post.channelId}`,
    );
    expect(card.getByRole('link', { name: /open in telegram/i })).toHaveAttribute('href', post.url);
    expect(requests).toContain('GET /single-posts?days=7&flagged=true&page=1&perPage=10');
    expect(screen.queryByText(/not checked yet|still checking/i)).toBeNull();
  });

  it('filters by channel, topic and text', async () => {
    const { requests } = renderApp('/single-posts');
    await screen.findByRole('option', { name: '@first_news' });
    const choose = (label: string, value: string) =>
      fireEvent.change(screen.getByLabelText(label), { target: { value } });
    choose('Which channels', 'mine');
    await waitFor(() => expect(requests[requests.length - 1]).toContain('followed=true'));
    choose('Which channels', 'ch-first-news');
    await waitFor(() =>
      expect(requests[requests.length - 1]).toContain('channels=ch-first-news&flagged=true'),
    );
    await screen.findByRole('option', { name: 'EU, NATO and the West' });
    choose('Which posts', 'eu_nato_west');
    await waitFor(() => expect(requests[requests.length - 1]).toContain('narrative=eu_nato_west'));
    choose('Which posts', 'all');
    await waitFor(() => expect(requests[requests.length - 1]).not.toContain('flagged'));
    choose('Search posts', 'nato');
    await waitFor(() => expect(requests[requests.length - 1]).toContain('q=nato'));
  });

  it('asks the server for the next page and starts again after a filter change', async () => {
    const { requests } = renderApp('/single-posts', reply({ total: 25 }));
    fireEvent.click(await screen.findByRole('button', { name: 'Page 3' }));
    await waitFor(() => expect(requests[requests.length - 1]).toContain('page=3'));
    expect(screen.getByText('25 posts')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Which posts'), { target: { value: 'all' } });
    await waitFor(() => expect(requests[requests.length - 1]).toContain('days=7&page=1'));
  });

  it('says how many posts are still to be checked', async () => {
    renderApp('/single-posts', reply({ unchecked: 1200, checking: true }));
    expect(await screen.findByText(/still checking 1,200 posts/i)).toBeInTheDocument();
  });

  it('says so when nothing is being checked, and when nothing was found', async () => {
    renderApp('/single-posts', reply({ total: 0, posts: [], unchecked: 1 }));
    expect(await screen.findByText('1 post not checked yet.')).toBeInTheDocument();
    expect(screen.getByText('No posts found')).toBeInTheDocument();
  });

  it('does not link to a channel that is not on the list', async () => {
    renderApp('/single-posts', reply({ total: 1, posts: [{ ...post, followed: false }] }));
    expect(await screen.findByText('not on your list')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: post.handle })).toBeNull();
  });

  it("is also on the channel's own page", async () => {
    const { requests } = renderApp('/channels/ch-first-news', reply({ total: 7 }));
    const section = within(
      await screen.findByRole('region', { name: 'Posted only by this channel' }),
    );
    expect(await section.findByText(post.text)).toBeInTheDocument();
    expect(requests).toContain(
      'GET /single-posts?days=7&channels=ch-first-news&flagged=true&page=1&perPage=3',
    );
    expect(section.getByRole('link', { name: /see all 7 marked/i })).toHaveAttribute(
      'href',
      '/single-posts?from=ch-first-news',
    );
  });
});
