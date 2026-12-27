import { Navigate, Outlet } from 'react-router-dom'
import { getDashboardPathForRole, useAuth } from '../context/AuthContext'

export function ProtectedRoute({ allowedRoles }) {
  const { isAuthenticated, role } = useAuth()

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  if (allowedRoles && !allowedRoles.includes(role)) {
    return <Navigate to={getDashboardPathForRole(role)} replace />
  }

  return <Outlet />
}
