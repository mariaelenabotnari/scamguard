import { NavLink } from 'react-router-dom';
import type { NavItemDto } from '../../dtos/layout.dto';
import { Icon, Logo } from '../ui';

export interface SidebarProps {
  items: readonly NavItemDto[];
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  isMobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({
  items,
  isCollapsed,
  onToggleCollapse,
  isMobileOpen,
  onCloseMobile,
}: SidebarProps) {
  const sidebarContent = (
    <aside
      aria-label="Primary Sidebar"
      className={`relative flex h-full flex-col justify-between bg-surface-sidebar py-7 transition-all duration-200 ${
        isCollapsed ? 'w-20 px-3' : 'w-60 px-6'
      }`}
    >
      {/* Edge Collapse Toggle Button (Desktop) */}
      <button
        type="button"
        onClick={onToggleCollapse}
        aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
        className="absolute -right-3.5 top-1/2 z-20 hidden h-7 w-7 -translate-y-1/2 items-center justify-center rounded-full border border-brand-100 bg-surface-card text-ink-primary shadow-pill transition-colors hover:bg-surface-banner lg:inline-flex"
      >
        <Icon name={isCollapsed ? 'chevron-right' : 'chevron-left'} className="text-[10px]" />
      </button>

      {/* Top Brand Emblem & Navigation */}
      <div className="space-y-8">
        <div className="flex flex-col items-center text-center">
          <Logo />
          {!isCollapsed ? (
            <span className="mt-2 text-sm font-extrabold tracking-tight text-ink-primary">
              ScamGuard
            </span>
          ) : null}
        </div>

        {/* Navigation Links */}
        <nav aria-label="Main Navigation" className="space-y-1.5">
          {items.map((item) => (
            <NavLink
              key={item.id}
              to={item.path}
              end={item.path === '/'}
              onClick={onCloseMobile}
              title={isCollapsed ? item.label : undefined}
              className={({ isActive }) =>
                `group flex items-center rounded-badge py-2.5 text-xs transition-colors ${
                  isCollapsed ? 'justify-center px-2' : 'justify-between px-3'
                } ${
                  isActive
                    ? 'bg-surface-banner/70 font-bold text-ink-primary'
                    : 'font-medium text-ink-muted hover:bg-surface-muted hover:text-ink-primary'
                }`
              }
            >
              {({ isActive }) => (
                <>
                  <div
                    className={`flex items-center ${isCollapsed ? 'justify-center' : 'gap-3.5'}`}
                  >
                    <span
                      className={`inline-flex h-5 w-5 shrink-0 items-center justify-center ${
                        isActive ? 'text-brand-700' : 'text-brand-600/80 group-hover:text-brand-700'
                      }`}
                    >
                      <Icon name={item.icon} />
                    </span>
                    {!isCollapsed ? <span className="truncate">{item.label}</span> : null}
                  </div>
                </>
              )}
            </NavLink>
          ))}
        </nav>
      </div>
    </aside>
  );

  return (
    <>
      {/* Desktop column: as high as the window, and stays in view while a long page scrolls */}
      <div className="hidden shrink-0 bg-surface-sidebar lg:block">
        <div className="sticky top-8 h-[calc(100vh-4rem)]">{sidebarContent}</div>
      </div>

      {/* Mobile Drawer Overlay */}
      {isMobileOpen ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation menu"
          className="fixed inset-0 z-50 flex lg:hidden"
        >
          <div className="fixed inset-0 bg-brand-900/40 backdrop-blur-xs" onClick={onCloseMobile} />
          <div className="relative z-10 flex h-full">
            {sidebarContent}
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close navigation drawer"
              className="m-3 inline-flex h-9 w-9 items-center justify-center rounded-full bg-surface-card text-ink-primary shadow-pill"
            >
              <Icon name="xmark" />
            </button>
          </div>
        </div>
      ) : null}
    </>
  );
}
