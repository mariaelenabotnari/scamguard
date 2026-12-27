import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../../app/router';
import { MOCK_SHELL_SUMMARY } from '../../mocks/layout.mock';
import { layoutService } from '../../services/layout.service';
import { signInForTest } from '../../test/session';

describe('AppShell Layout (Sidebar, Topbar, Full Width)', () => {
  beforeEach(signInForTest);

  it('renders ScamGuard shell with brand logo, 4 nav items, and Topbar with avatar menu', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    // Brand & Main Header
    expect(screen.getByText('ScamGuard')).toBeInTheDocument();
    expect(await screen.findByRole('heading', { name: /^overview$/i })).toBeInTheDocument();

    // Navigation items
    expect(screen.getByRole('link', { name: /overview/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /clusters/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /^channels$/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /alerts/i })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /settings/i })).toBeNull();

    // Topbar avatar button with initials
    const avatarBtn = screen.getByRole('button', { name: /user menu for maria/i });
    expect(avatarBtn).toBeInTheDocument();
    expect(avatarBtn).toHaveTextContent('MA');

    // Click avatar button to open dropdown
    fireEvent.click(avatarBtn);
    expect(screen.getByText('maria')).toBeInTheDocument();
    expect(screen.getByText('maria@example.com')).toBeInTheDocument();
    expect(screen.getByRole('menuitem', { name: /log out/i })).toBeInTheDocument();
  });

  it('supports sidebar collapse and mobile drawer toggle', () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    // Collapse desktop sidebar
    const collapseBtn = screen.getByRole('button', { name: /collapse sidebar/i });
    fireEvent.click(collapseBtn);
    expect(screen.getByRole('button', { name: /expand sidebar/i })).toBeInTheDocument();

    // Open and close mobile drawer
    const openMenuBtn = screen.getByRole('button', { name: /open navigation menu/i });
    fireEvent.click(openMenuBtn);
    expect(screen.getByRole('dialog', { name: /mobile navigation menu/i })).toBeInTheDocument();

    const closeMenuBtn = screen.getByRole('button', { name: /close navigation drawer/i });
    fireEvent.click(closeMenuBtn);
    expect(
      screen.queryByRole('dialog', { name: /mobile navigation menu/i }),
    ).not.toBeInTheDocument();
  });

  it('navigates across routes from sidebar links and search bar submission', async () => {
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );

    // Click Clusters link in sidebar
    const clustersLink = screen.getByRole('link', { name: /clusters/i });
    fireEvent.click(clustersLink);
    expect(await screen.findByRole('heading', { name: /clusters/i })).toBeInTheDocument();

    // Submit search query in Topbar
    const searchInput = screen.getByLabelText(/search channels, messages, or clusters/i);
    fireEvent.change(searchInput, { target: { value: 'chisinau' } });
    fireEvent.submit(screen.getByRole('search'));
    expect(screen.getByRole('heading', { name: /search results/i })).toBeInTheDocument();
  });

  it('shows the real number of open alerts on the Alerts link, and nothing when there are none', async () => {
    const spy = vi.spyOn(layoutService, 'getShellSummary');
    spy.mockResolvedValue({ ...MOCK_SHELL_SUMMARY, unreadAlertsCount: 7 });
    const { unmount } = render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('link', { name: /alerts\s*7/i })).toBeInTheDocument();
    unmount();

    spy.mockResolvedValue({ ...MOCK_SHELL_SUMMARY, unreadAlertsCount: 0 });
    render(
      <MemoryRouter initialEntries={['/']}>
        <AppRoutes />
      </MemoryRouter>,
    );
    const alerts = await screen.findByRole('link', { name: /^alerts$/i });
    expect(alerts).toBeInTheDocument();
    spy.mockRestore();
  });
});
