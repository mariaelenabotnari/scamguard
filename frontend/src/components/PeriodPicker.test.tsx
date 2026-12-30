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
    await choose('3 days');
    cleanup();
    const { requests } = renderApp('/messages');
    await screen.findAllByRole('article');
    expect(screen.getByRole('radio', { name: '3 days' })).toBeChecked();
    expect(requests).toContain('GET /groups?days=3');
  });

  it.each([
    'not json',
    '{"kind":"days","days":9999}',
    'null',
    '{"kind":"all"}', // offered by an earlier version
    '[]',
    '{"kind":"dates","from":"2026-12-09","to":"2026-12-01"}',
  ])('uses 7 days when the saved value is %s', async (saved) => {
    localStorage.setItem('scamguard_period', saved);
    renderApp('/');
    expect(await screen.findByRole('radio', { name: '7 days' })).toBeChecked();
  });

  it('can be two dates, which are remembered too', async () => {
    const first = renderApp('/messages');
    await choose('Custom dates');
    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-03-01' } });
    fireEvent.change(screen.getByLabelText('To'), { target: { value: '2026-03-15' } });
    await waitFor(() =>
      expect(first.requests).toContain('GET /groups?from=2026-03-01&to=2026-03-15'),
    );
    cleanup();

    const { requests } = renderApp('/suggestions');
    await waitFor(() =>
      expect(requests).toContain('GET /suggestions?from=2026-03-01&to=2026-03-15'),
    );
    expect(screen.getByLabelText('From')).toHaveValue('2026-03-01');
    expect(screen.getByLabelText('To')).toHaveValue('2026-03-15');
  });

  it('starts custom dates from the period chosen before', async () => {
    renderApp('/');
    await choose('30 days');
    await choose('Custom dates');
    const day = (label: string) => Date.parse(screen.getByLabelText<HTMLInputElement>(label).value);
    expect((day('To') - day('From')) / 86_400_000).toBe(30);
  });

  it.each([
    ['2026-03-20', '2026-03-15', 'The first date must not be after the last date.'],
    ['', '2026-03-15', 'Choose both dates.'],
    ['0002-03-01', '2026-03-15', 'Choose dates from 2013 or later.'],
    ['2026-03-01', '2099-01-01', "The last date can't be in the future."],
  ])('explains why %s to %s cannot be used and does not ask for it', async (from, to, message) => {
    const { requests } = renderApp('/messages');
    await choose('Custom dates');
    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-03-01' } });
    fireEvent.change(screen.getByLabelText('To'), { target: { value: to } });
    fireEvent.change(screen.getByLabelText('From'), { target: { value: from } });
    expect(screen.getByRole('alert')).toHaveTextContent(message);
    expect(requests.filter((r) => r.includes(`from=${from}&to=${to}`))).toHaveLength(0);
  });
});
