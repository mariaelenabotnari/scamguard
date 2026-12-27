import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useCurrentUser } from '../useSession';

/** Pages behind this need an account; others start at register, and get to the page after it. */
export function RequireAuth() {
  const location = useLocation();
  if (!useCurrentUser()) {
    return (
      <Navigate to="/register" replace state={{ from: location.pathname + location.search }} />
    );
  }
  return <Outlet />;
}

/** Login and register make no sense once logged in. */
export function GuestOnly() {
  const { state } = useLocation();
  if (useCurrentUser()) {
    const from = (state as { from?: string } | null)?.from;
    return <Navigate to={from ?? '/'} replace />;
  }
  return <Outlet />;
}
