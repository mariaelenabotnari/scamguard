import React, { useState } from 'react';
import type { AuthUserDto } from '../../dtos/auth.dto';
import { useClickOutside } from '../../lib/useClickOutside';
import { Icon } from '../ui';
import { NotificationBell } from './NotificationBell';

export interface TopbarProps {
  searchQuery: string;
  onSearchChange: (value: string) => void;
  onSearchSubmit: (query: string) => void;
  user: AuthUserDto | null;
  onSignOut?: () => void;
  onOpenMobileMenu: () => void;
}

export function Topbar({
  searchQuery,
  onSearchChange,
  onSearchSubmit,
  user,
  onSignOut,
  onOpenMobileMenu,
}: TopbarProps) {
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false);
  const userMenuRef = useClickOutside<HTMLDivElement>(isUserMenuOpen, () =>
    setIsUserMenuOpen(false),
  );

  const handleFormSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSearchSubmit(searchQuery);
  };

  return (
    <header className="flex flex-wrap items-center justify-between gap-4 pb-5">
      {/* Left: Mobile Drawer Trigger + Search Input */}
      <div className="flex flex-1 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="inline-flex h-10 w-10 items-center justify-center rounded-badge bg-surface-card text-ink-primary shadow-card lg:hidden"
        >
          <Icon name="bars" />
        </button>

        <form
          role="search"
          onSubmit={handleFormSubmit}
          className="flex w-full max-w-md items-center gap-3 rounded-badge bg-surface-card px-3.5 py-2 shadow-card"
        >
          <Icon name="magnifying-glass" className="text-sm text-ink-muted" />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search your channels and their posts"
            aria-label="Search your channels and their posts"
            className="w-full bg-transparent text-xs font-medium text-ink-primary placeholder:text-ink-muted focus:outline-none"
          />
        </form>
      </div>

      {/* Right Controls: Notifications, User Menu */}
      <div className="flex items-center gap-3">
        <NotificationBell />

        {/* User Profile Avatar & Menu */}
        {user ? (
          <div ref={userMenuRef} className="relative">
            <button
              type="button"
              onClick={() => setIsUserMenuOpen((prev) => !prev)}
              aria-label={`User menu for ${user.username}`}
              aria-expanded={isUserMenuOpen}
              className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-brand-800 text-xs font-bold text-white shadow-card transition-all hover:ring-2 hover:ring-brand-400"
            >
              {user.username.slice(0, 2).toUpperCase()}
            </button>

            {isUserMenuOpen ? (
              <div
                role="menu"
                aria-label="User account actions"
                className="absolute right-0 top-11 z-30 w-52 rounded-card border border-brand-100 bg-surface-card p-3 shadow-card animate-in fade-in zoom-in-95"
              >
                <div className="border-b border-brand-100/60 pb-2.5">
                  <p className="truncate text-xs font-bold text-ink-primary">{user.username}</p>
                  <p className="truncate text-[11px] font-medium text-ink-muted">{user.email}</p>
                </div>

                <div className="pt-2">
                  <button
                    type="button"
                    onClick={() => {
                      setIsUserMenuOpen(false);
                      onSignOut?.();
                    }}
                    role="menuitem"
                    className="flex w-full items-center gap-2 rounded-badge px-2.5 py-1.5 text-xs font-semibold text-status-dangerText transition-colors hover:bg-status-dangerBg"
                  >
                    <Icon name="right-from-bracket" className="text-xs" />
                    <span>Log out</span>
                  </button>
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    </header>
  );
}
