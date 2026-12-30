import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { API, renderApp } from '../../../test/render-app';

const detail = API['/groups/:id'];

describe('Repeated messages', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('shows each message once, possible disinformation first, with who posted it and when', async () => {
    renderApp('/messages');
    const cards = await screen.findAllByRole('article');
    expect(cards).toHaveLength(API['/groups'].length);
    const first = within(cards[0]);
    expect(first.getByText('Possible disinformation: EU, NATO and the West')).toBeInTheDocument();
    expect(first.getByRole('heading')).toHaveTextContent('3 channels posted this within 60 min');
    const channels = within(first.getByRole('list')).getAllByRole('listitem');
    expect(channels.map((c) => c.textContent)).toEqual([
      'First@first_news',
      '+5 min@second_newsEdited copy',
      '+60 min@third_newsnot on your list AddSame text',
    ]);
    // Channels of other accounts can't be opened.
    expect(first.queryByRole('link', { name: '@third_news' })).toBeNull();
    expect(first.getByRole('link', { name: '@second_news' })).toHaveAttribute(
      'href',
      '/channels/ch-second-news',
    );
  });

  it('filters by period and topic', async () => {
    const { requests } = renderApp('/messages');
    await screen.findAllByRole('article');
    expect(requests).toContain('GET /groups?days=7');
    fireEvent.click(screen.getByRole('radio', { name: '30 days' }));
    await waitFor(() => expect(requests).toContain('GET /groups?days=30'));

    await screen.findByRole('option', { name: 'EU, NATO and the West' });
    fireEvent.change(screen.getByLabelText('Which messages'), {
      target: { value: 'eu_nato_west' },
    });
    await waitFor(() =>
      expect(requests).toContain('GET /groups?days=30&narrative=eu_nato_west&flagged=true'),
    );
  });

  it('groups by channels that repeat each other and opens what they share', async () => {
    renderApp('/messages');
    fireEvent.click(await screen.findByRole('tab', { name: 'By channels' }));
    const pairs = within(screen.getByRole('list', { name: /repeat each other/i }));
    const [pair] = pairs.getAllByRole('button');
    expect(pair).toHaveTextContent(
      '@first_news@second_news2 same messages, 1 marked as possible disinformation',
    );
    fireEvent.click(pair);
    expect(await screen.findAllByRole('article')).toHaveLength(2);
    fireEvent.click(screen.getByRole('button', { name: /stop showing only/i }));
    expect(screen.queryByRole('button', { name: /stop showing only/i })).toBeNull();
  });

  describe('with more messages than fit on one page', () => {
    const [group] = API['/groups'];
    const many = Array.from({ length: 20 }, (_, i) => ({
      ...group,
      id: `g${i + 1}`,
      text: `Message number ${i + 1}`,
    }));
    const replies = { 'GET /groups': { status: 200, body: many } };
    const texts = () => screen.getAllByText(/^Message number/).map((el) => el.textContent);

    it('shows one page at a time', async () => {
      renderApp('/messages', replies);
      const pages = within(await screen.findByRole('navigation', { name: 'Pages' }));
      expect(texts()).toHaveLength(8);
      expect(screen.getByText('1 to 8 of 20')).toBeInTheDocument();
      expect(pages.getByRole('button', { name: 'Previous' })).toBeDisabled();

      fireEvent.click(pages.getByRole('button', { name: 'Next' }));
      expect(texts()[0]).toBe('Message number 9');
      expect(pages.getByRole('button', { name: 'Page 2' })).toHaveAttribute('aria-current', 'page');

      fireEvent.click(pages.getByRole('button', { name: 'Page 3' }));
      expect(texts()).toHaveLength(4);
      expect(pages.getByRole('button', { name: 'Next' })).toBeDisabled();
    });

    it('opens the page in the address and returns to the first page when a filter changes', async () => {
      renderApp('/messages?page=2', replies);
      await screen.findByRole('navigation', { name: 'Pages' });
      expect(texts()[0]).toBe('Message number 9');
      fireEvent.change(screen.getByLabelText('Sort by'), { target: { value: 'newest' } });
      expect(texts()[0]).toBe('Message number 1');
    });

    it('comes back to the same page of the list from a message', async () => {
      renderApp('/messages?sort=newest&page=2', {
        'GET /groups': {
          status: 200,
          body: many.map((g, i) => (i === 8 ? { ...g, id: detail.id } : g)),
        },
      });
      const [link] = await screen.findAllByRole('link', { name: /compare the posts/i });
      fireEvent.click(link);
      expect(
        await screen.findByRole('heading', { name: /3 channels within/i }),
      ).toBeInTheDocument();
      const back = within(screen.getByRole('main')).getByRole('link', {
        name: 'Repeated messages',
      });
      expect(back).toHaveAttribute('href', '/messages?sort=newest&page=2');
    });

    it.each(['99', '-1', 'abc'])('still shows messages for page=%s', async (page) => {
      renderApp(`/messages?page=${page}`, replies);
      await screen.findByRole('navigation', { name: 'Pages' });
      expect(texts().length).toBeGreaterThan(0);
    });
  });

  it('shows a server error with a way to try again', async () => {
    renderApp('/messages', {
      'GET /groups': { status: 500, body: { error: { code: 'X', message: 'Database is locked' } } },
    });
    expect(await screen.findByText('Database is locked')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument();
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
