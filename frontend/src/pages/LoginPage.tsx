import { Navigate, useLocation, useNavigate } from 'react-router-dom'

import { LoginForm } from '../components/auth/LoginForm'
import { AuthLayout } from '../components/layout/AuthLayout'
import { useAuth } from '../context/AuthContext'

export default function LoginPage() {
  const { status } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from ?? '/'

  if (status === 'authenticated') {
    return <Navigate to={from} replace />
  }

  return (
    <AuthLayout title="Sign in" subtitle="Use your Veltrix account">
      <LoginForm onSuccess={() => navigate(from, { replace: true })} />
    </AuthLayout>
  )
}
