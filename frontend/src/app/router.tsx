import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { GuestOnly, RequireAuth } from '../features/auth/components/RouteGuards';
import { LoginPage } from '../features/auth/pages/LoginPage';
import { RegisterPage } from '../features/auth/pages/RegisterPage';
import { ChannelDetailPage } from '../features/channels/pages/ChannelDetailPage';
import { ChannelsPage } from '../features/channels/pages/ChannelsPage';
import { SuggestionsPage } from '../features/channels/pages/SuggestionsPage';
import { MessagePage } from '../features/messages/pages/MessagePage';
import { MessagesPage } from '../features/messages/pages/MessagesPage';
import { SinglePostsPage } from '../features/messages/pages/SinglePostsPage';
import { NotFoundPage } from '../features/misc/pages/NotFoundPage';
import { SearchPage } from '../features/search/pages/SearchPage';
import { StyleguidePage } from '../features/styleguide/pages/StyleguidePage';

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<GuestOnly />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
      </Route>
      <Route element={<RequireAuth />}>
        <Route path="/" element={<ChannelsPage />} />
        {/* Addresses of earlier versions. */}
        <Route path="/channels" element={<Navigate to="/" replace />} />
        <Route path="/overview" element={<Navigate to="/" replace />} />
        <Route path="/alerts" element={<Navigate to="/" replace />} />
        <Route path="/channels/:channelId" element={<ChannelDetailPage />} />
        <Route path="/messages" element={<MessagesPage />} />
        <Route path="/messages/:groupId" element={<MessagePage />} />
        <Route path="/single-posts" element={<SinglePostsPage />} />
        <Route path="/suggestions" element={<SuggestionsPage />} />
        <Route path="/search" element={<SearchPage />} />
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
