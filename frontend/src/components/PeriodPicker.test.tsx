import { cleanup, fireEvent, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { renderApp } from '../test/render-app';

const choose = async (name: string) => fireEvent.click(await screen.findByRole('radio', { name }));

describe('The chosen period', () => {
  afterEach(() => vi.unstubAllGlobals());

  it('stays the same on every page', async () => {
    const { requests } = renderApp('/');
    await choose('30 days');
    fireEvent.click(screen.getAllByRole('link', { name: 'Suggested channels' })[0]);
    await waitFor(() => expect(requests).toContain('GET /suggestions?days=30'));
    expect(screen.getByRole('radio', { name: '30 days' })).toBeChecked();

    fireEvent.click(screen.getAllByRole('link', { name: 'Repeated messages' })[0]);
    await screen.findAllByRole('article');
    expect(screen.getByRole('radio', { name: '30 days' })).toBeChecked();
    expect(requests).not.toContain('GET /suggestions?days=7');
  });

  it('is still there after a reload', async () => {
    renderApp('/');
    await choose('All time');
    cleanup();
    const { requests } = renderApp('/messages');
    await screen.findAllByRole('article');
    expect(screen.getByRole('radio', { name: 'All time' })).toBeChecked();
    expect(requests).toContain('GET /groups');
  });

  it.each(['not json', '{"kind":"days","days":9999}', 'null', '[]'])(
    'uses 7 days when the saved value is %s',
    async (saved) => {
      localStorage.setItem('scamguard_period', saved);
      renderApp('/');
      expect(await screen.findByRole('radio', { name: '7 days' })).toBeChecked();
    },
  );
});
