import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { AuthProvider, getDashboardPathForRole, useAuth } from './context/AuthContext'
import { LanguageProvider } from './context/LanguageContext'
import { ProtectedRoute } from './routes/ProtectedRoute'
import { AppLayout } from './components/layout/AppLayout'

import { LoginPage } from './pages/auth/LoginPage'
import { RegisterPage } from './pages/auth/RegisterPage'
import { ForgotPasswordPage } from './pages/auth/ForgotPasswordPage'
import { ResetPasswordPage } from './pages/auth/ResetPasswordPage'

import { PatientDashboardPage } from './pages/patient/PatientDashboardPage'
import { PatientProfilePage } from './pages/patient/PatientProfilePage'
import { MedicineSafetyPage } from './pages/patient/MedicineSafetyPage'
import { PrescriptionReaderPage } from './pages/patient/PrescriptionReaderPage'
import { RemindersPage } from './pages/patient/RemindersPage'
import { HealthRecordsPage } from './pages/patient/HealthRecordsPage'
import { AiAssistantPage } from './pages/patient/AiAssistantPage'

import { DoctorDashboardPage } from './pages/doctor/DoctorDashboardPage'
import { CaregiverDashboardPage } from './pages/caregiver/CaregiverDashboardPage'

function RootRedirect() {
  const { isAuthenticated, role } = useAuth()
  if (!isAuthenticated) return <Navigate to="/login" replace />
  return <Navigate to={getDashboardPathForRole(role)} replace />
}

function LayoutShell() {
  return (
    <AppLayout>
      <Outlet />
    </AppLayout>
  )
}

export default function App() {
  return (
    <LanguageProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<RootRedirect />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />
            <Route path="/forgot-password" element={<ForgotPasswordPage />} />
            <Route path="/reset-password" element={<ResetPasswordPage />} />

            {/* Authenticated routes wrapped in AppLayout */}
            <Route element={<ProtectedRoute />}>
              <Route element={<LayoutShell />}>
                {/* Patient routes */}
                <Route element={<ProtectedRoute allowedRoles={['patient']} />}>
                  <Route path="/patient" element={<PatientDashboardPage />} />
                  <Route path="/patient/safety-checker" element={<MedicineSafetyPage />} />
                  <Route path="/patient/prescription-reader" element={<PrescriptionReaderPage />} />
                  <Route path="/patient/reminders" element={<RemindersPage />} />
                  <Route path="/patient/health-records" element={<HealthRecordsPage />} />
                  <Route path="/patient/ai-assistant" element={<AiAssistantPage />} />
                </Route>

                {/* Shared profile route for any verified role */}
                <Route path="/patient/profile" element={<PatientProfilePage />} />

                {/* Doctor routes */}
                <Route element={<ProtectedRoute allowedRoles={['doctor']} />}>
                  <Route path="/doctor" element={<DoctorDashboardPage />} />
                </Route>

                {/* Caregiver routes */}
                <Route element={<ProtectedRoute allowedRoles={['caregiver']} />}>
                  <Route path="/caregiver" element={<CaregiverDashboardPage />} />
                  <Route path="/caregiver/reminders" element={<RemindersPage />} />
                </Route>
              </Route>
            </Route>

            <Route path="*" element={<RootRedirect />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </LanguageProvider>
  )
}
