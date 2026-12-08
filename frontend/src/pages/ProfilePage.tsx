import { useNavigate } from 'react-router-dom'

import { ChangePasswordForm } from '../components/profile/ChangePasswordForm'
import { ProfileDetailsForm } from '../components/profile/ProfileDetailsForm'
import { ProfileHeaderCard } from '../components/profile/ProfileHeaderCard'
import { SessionSecurityPanel } from '../components/profile/SessionSecurityPanel'
import { useAuth } from '../context/AuthContext'

export default function ProfilePage() {
  const { user, updateProfile, logout, logoutAll } = useAuth()
  const navigate = useNavigate()

  if (!user) return null

  async function signOut() {
    await logout()
    navigate('/login', { replace: true })
  }

  async function signOutAll() {
    await logoutAll()
    navigate('/login', { replace: true })
  }

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Profile</h1>

      <ProfileHeaderCard user={user} />

      <div className="grid items-start gap-6 xl:grid-cols-2">
        <ProfileDetailsForm user={user} onSave={updateProfile} />
        <ChangePasswordForm
          onChanged={() => {
            // Backend revoked all sessions; clear local state and re-login.
            void signOut()
          }}
        />
      </div>

      <SessionSecurityPanel onSignOut={signOut} onSignOutAll={signOutAll} />
    </div>
  )
}
