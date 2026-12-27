import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AlertsPage } from '../features/alerts/pages/AlertsPage';
import { GuestOnly, RequireAuth } from '../features/auth/components/RouteGuards';
import { LoginPage } from '../features/auth/pages/LoginPage';
import { RegisterPage } from '../features/auth/pages/RegisterPage';
import { ChannelDetailPage } from '../features/channels/pages/ChannelDetailPage';
import { DashboardPage } from '../features/dashboard/pages/DashboardPage';
import { MessagePage } from '../features/messages/pages/MessagePage';
import { MessagesPage } from '../features/messages/pages/MessagesPage';
import { NotFoundPage } from '../features/misc/pages/NotFoundPage';
import { SearchPage } from '../features/search/pages/SearchPage';
import { StyleguidePage } from '../features/styleguide/pages/StyleguidePage';
import { WatchlistPage } from '../features/watchlist/pages/WatchlistPage';

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<GuestOnly />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>
      <Route element={<RequireAuth />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/overview" element={<DashboardPage />} />
        <Route path="/channels" element={<WatchlistPage />} />
        <Route path="/channels/:channelId" element={<ChannelDetailPage />} />
        <Route path="/messages" element={<MessagesPage />} />
        <Route path="/messages/:groupId" element={<MessagePage />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/styleguide" element={<StyleguidePage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
