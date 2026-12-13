import { Navigate, Outlet, useLocation } from 'react-router-dom';
import useAuthStore from '../../store/useAuthStore';

/** Sends guests to the login page (and back afterwards); optionally limits by role. */
export default function ProtectedRoute({ role }) {
  const user = useAuthStore((state) => state.user);
  const location = useLocation();

  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  }
  if (role && user.role !== role) return <Navigate to="/" replace />;
  return <Outlet />;
}
