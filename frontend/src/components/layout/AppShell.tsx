import {
  BarChart3,
  ChevronsLeft,
  FileStack,
  LogOut,
  MessageSquare,
  ScrollText,
  User,
  Users,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'

import { useAuth } from '../../context/AuthContext'
import { useRole } from '../../context/RoleContext'
import { BrandLogo } from '../common/BrandLogo'
import { RoleBadge } from '../common/RoleBadge'

const SIDEBAR_COLLAPSED_KEY = 'veltrix.sidebar.collapsed'

const NAV = [
  { to: '/', label: 'Analyst Chat', icon: MessageSquare, end: true },
  { to: '/dashboard', label: 'Dashboard', icon: BarChart3, end: false },
  { to: '/docs', label: 'Documents', icon: FileStack, end: false },
  { to: '/profile', label: 'Profile', icon: User, end: false },
] as const

function initialsFrom(name: string): string {
  return (
    name
      .split(' ')
      .map((p) => p[0])
      .filter(Boolean)
      .slice(0, 2)
      .join('')
      .toUpperCase() || '?'
  )
}

export function AppShell() {
  const { user, logout } = useAuth()
  const { canUseLeadership } = useRole()
  const navigate = useNavigate()
  const [collapsed, setCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === 'true'
    } catch {
      return false
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem(SIDEBAR_COLLAPSED_KEY, String(collapsed))
    } catch {
      // Ignore storage errors (e.g., private mode / quota)
    }
  }, [collapsed])

  const appName = import.meta.env.APP_NAME
  const shortBrand = 'Veltrix'

  async function handleLogout() {
    await logout()
    navigate('/login', { replace: true })
  }

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    [
      'relative flex items-center rounded-lg py-2.5 text-sm font-medium transition',
      collapsed ? 'justify-center px-2' : 'gap-3 px-3',
      isActive
        ? 'bg-slate-100 text-slate-900'
        : 'text-slate-500 hover:bg-slate-50 hover:text-slate-900',
    ].join(' ')

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900">
      <aside
        className={`sticky top-0 flex h-screen shrink-0 flex-col border-r border-slate-200 bg-white transition-[width] duration-200 ${
          collapsed ? 'w-[4.5rem]' : 'w-72'
        }`}
      >
        {/* Brand */}
        <div
          className={`flex items-center border-b border-slate-100 ${
            collapsed ? 'justify-center px-2 py-3' : 'justify-between gap-2 px-3 py-3'
          }`}
        >
          {collapsed ? (
            <button
              type="button"
              onClick={() => setCollapsed(false)}
              className="rounded-xl hover:opacity-90"
              aria-label="Expand sidebar"
              title="Expand sidebar"
            >
              <BrandLogo size={36} />
            </button>
          ) : (
            <>
              <div className="flex min-w-0 items-center gap-2.5" title={appName}>
                <BrandLogo size={36} />
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold tracking-tight">
                    {shortBrand}
                  </p>
                  <p className="truncate text-[11px] text-slate-400">Appliances Analyst</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setCollapsed(true)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-800"
                aria-label="Collapse sidebar"
                title="Collapse sidebar"
              >
                <ChevronsLeft className="h-4 w-4" />
              </button>
            </>
          )}
        </div>

        {/* Nav */}
        <nav className="flex flex-1 flex-col gap-0.5 px-2 py-3" aria-label="Main">
          {!collapsed && (
            <p className="mb-1 px-3 text-[10px] font-semibold uppercase tracking-wider text-slate-400">
              Workspace
            </p>
          )}
          {NAV.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              title={collapsed ? item.label : undefined}
              className={linkClass}
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <span
                      className="absolute inset-y-1.5 left-0 w-[3px] rounded-full bg-slate-800"
                      aria-hidden
                    />
                  )}
                  <item.icon className="h-4 w-4 shrink-0" aria-hidden />
                  {!collapsed && item.label}
                </>
              )}
            </NavLink>
          ))}
          {canUseLeadership && (
            <>
              <NavLink
                to="/activity"
                title={collapsed ? 'Activity' : undefined}
                className={linkClass}
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <span
                        className="absolute inset-y-1.5 left-0 w-[3px] rounded-full bg-slate-800"
                        aria-hidden
                      />
                    )}
                    <ScrollText className="h-4 w-4 shrink-0" aria-hidden />
                    {!collapsed && 'Activity'}
                  </>
                )}
              </NavLink>
              <NavLink
                to="/users"
                title={collapsed ? 'Users' : undefined}
                className={linkClass}
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <span
                        className="absolute inset-y-1.5 left-0 w-[3px] rounded-full bg-slate-800"
                        aria-hidden
                      />
                    )}
                    <Users className="h-4 w-4 shrink-0" aria-hidden />
                    {!collapsed && 'Users'}
                  </>
                )}
              </NavLink>
            </>
          )}
        </nav>

        {/* Account footer */}
        <div className="border-t border-slate-100 p-2">
          {user &&
            (collapsed ? (
              <div className="flex flex-col items-center gap-2">
                <Link
                  to="/profile"
                  title={user.full_name}
                  className="flex h-9 w-9 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  {initialsFrom(user.full_name)}
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  title="Sign out"
                  aria-label="Sign out"
                  className="rounded-lg p-2 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                >
                  <LogOut className="h-4 w-4" aria-hidden />
                </button>
              </div>
            ) : (
              <div className="space-y-1">
                <Link
                  to="/profile"
                  className="flex items-center gap-3 rounded-lg px-2 py-2 hover:bg-slate-50"
                >
                  <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-900 text-xs font-semibold text-white">
                    {initialsFrom(user.full_name)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-sm font-medium text-slate-900">
                      {user.full_name}
                    </span>
                    <span className="mt-0.5 flex items-center gap-1.5">
                      <span className="truncate text-xs text-slate-500">{user.email}</span>
                      <RoleBadge role={user.default_role} compact />
                    </span>
                  </span>
                </Link>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium text-slate-500 hover:bg-rose-50 hover:text-rose-700"
                >
                  <LogOut className="h-4 w-4 shrink-0" aria-hidden />
                  Sign out
                </button>
              </div>
            ))}
        </div>
      </aside>

      <main className="min-w-0 flex-1 px-6 py-6 lg:px-8">
        <Outlet />
      </main>
    </div>
  )
}
