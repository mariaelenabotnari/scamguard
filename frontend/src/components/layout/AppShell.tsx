import { useQuery } from '@tanstack/react-query';
import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useCurrentUser } from '../../features/auth/useSession';
import { authService } from '../../services/auth.service';
import { layoutService, NAV_ITEMS } from '../../services/layout.service';
import { AnalysisBanner } from './AnalysisBanner';
import { Sidebar } from './Sidebar';
import { Topbar } from './Topbar';

export interface AppShellProps {
  children: React.ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const navigate = useNavigate();
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');
  const user = useCurrentUser();

  // The alerts badge shows the real number of open alerts, and nothing when there are none.
  const summary = useQuery({ queryKey: ['summary'], queryFn: layoutService.summary });
  const unreadAlertsCount = summary.data?.unreadAlertsCount ?? 0;
  const navItems = NAV_ITEMS.map((item) =>
    item.id === 'alerts' && unreadAlertsCount > 0
      ? { ...item, badgeCount: unreadAlertsCount }
      : item,
  );

  const handleSearchSubmit = (query: string) => {
    const trimmed = query.trim();
    if (trimmed) {
      navigate(`/search?q=${encodeURIComponent(trimmed)}`);
    } else {
      navigate('/search');
    }
  };

  const handleSignOut = async () => {
    await authService.logout();
  };

  return (
    <div className="min-h-screen bg-surface-canvas p-2 sm:p-5 lg:p-8">
      <div className="mx-auto flex min-h-[calc(100vh-4rem)] max-w-[1440px] flex-col overflow-hidden rounded-shell bg-surface-app shadow-shell lg:flex-row">
        {/* Left Navigation Column */}
        <Sidebar
          items={navItems}
          isCollapsed={isSidebarCollapsed}
          onToggleCollapse={() => setIsSidebarCollapsed((prev) => !prev)}
          isMobileOpen={isMobileMenuOpen}
          onCloseMobile={() => setIsMobileMenuOpen(false)}
        />

        {/* Full-width Main Workspace Column */}
        <div className="flex min-w-0 flex-1 flex-col px-5 py-6 sm:px-8">
          <Topbar
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            onSearchSubmit={handleSearchSubmit}
            unreadAlertsCount={unreadAlertsCount}
            user={user}
            onSignOut={handleSignOut}
            onOpenMobileMenu={() => setIsMobileMenuOpen(true)}
            onOpenAlerts={() => navigate('/alerts')}
          />

          <main className="flex-1">
            <AnalysisBanner />
            {children}
          </main>
        </div>
      </div>
    </div>
  );
}
