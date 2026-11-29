import { useMemo } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useAuth } from '../store/AuthContext'
import { useTheme } from '../store/ThemeContext'
import { roleLabel } from '../lib/format'
import Button from './ui/Button'

export function Icon({ name, size = 18 }: { name: string; size?: number }) {
  const paths: Record<string, JSX.Element> = {
    dashboard: <path d="M3 13h8V3H3v10Zm0 8h8v-6H3v6Zm10 0h8V11h-8v10Zm0-18v6h8V3h-8Z" strokeLinejoin="round" />,
    requests: <path d="M9 5H7a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V7a2 2 0 0 0-2-2h-2m-4 0V3m0 2a2 2 0 1 0 0 .01M9 12h6m-6 4h6" strokeLinecap="round" strokeLinejoin="round" />,
    new: <path d="M12 5v14m-7-7h14" strokeLinecap="round" />,
    quotations: <path d="M20 7l-8-4-8 4m16 0l-8 4m8-4v10l-8 4m-8-4V7m0 0l8 4m-8-4L12 11m0 0v10" strokeLinecap="round" strokeLinejoin="round" />,
    approvals: <path d="M9 12l2 2 4-4m5.5 2a9 9 0 1 1-18 0 9 9 0 0 1 18 0Z" strokeLinecap="round" strokeLinejoin="round" />,
    budget: <path d="M3 17l6-6 4 4 8-8m0 0h-5m5 0v5" strokeLinecap="round" strokeLinejoin="round" />,
    po: <path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8l-5-5Zm0 0v5h5M9 13h6m-6 4h6" strokeLinecap="round" strokeLinejoin="round" />,
    vendors: <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2m12-15a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM12 11a4 4 0 1 1 0-8 4 4 0 0 1 0 8Z" strokeLinecap="round" strokeLinejoin="round" />,
    users: <path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2m14-14a3.5 3.5 0 1 1-7 0 3.5 3.5 0 0 1 7 0Zm10 14v-2a4 4 0 0 0-3-3.87M17 3.13a3.5 3.5 0 0 1 0 6.74" strokeLinecap="round" strokeLinejoin="round" />,
    departments: <path d="M3 21h18M5 21V7l7-4 7 4v14M9 21v-4h6v4M9 11h.01M15 11h.01M12 11h.01" strokeLinecap="round" strokeLinejoin="round" />,
    audit: <path d="M9 12h6m-6 4h6m2 5H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5.586a1 1 0 0 1 .707.293l5.414 5.414a1 1 0 0 1 .293.707V19a2 2 0 0 1-2 2Z" strokeLinecap="round" strokeLinejoin="round" />,
    health: <path d="M22 12h-4l-3 8L9 4l-3 8H2" strokeLinecap="round" strokeLinejoin="round" />,
    logout: <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4m10 14l5-5-5-5m5 5H9" strokeLinecap="round" strokeLinejoin="round" />,
    sun: <g><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32 1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" strokeLinecap="round" /></g>,
    moon: <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79Z" strokeLinecap="round" strokeLinejoin="round" />,
  }
  return (
    <svg className="nav-icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" width={size} height={size} aria-hidden="true">
      {paths[name] ?? paths.dashboard}
    </svg>
  )
}

export interface NavItemDef { label: string; to: string; icon: string; roles: string[] }

export const NAV_ITEMS: NavItemDef[] = [
  { label: 'Dashboard', to: '/dashboard', icon: 'dashboard', roles: ['employee', 'dept_manager', 'finance_approver', 'procurement_officer', 'admin'] },
  { label: 'Requests', to: '/requests', icon: 'requests', roles: ['employee', 'dept_manager', 'finance_approver', 'procurement_officer', 'admin'] },
  { label: 'New Request', to: '/requests/new', icon: 'new', roles: ['employee'] },
  { label: 'Approvals', to: '/approvals', icon: 'approvals', roles: ['dept_manager'] },
  { label: 'Finance Queue', to: '/finance/approvals', icon: 'approvals', roles: ['finance_approver'] },
  { label: 'Budget', to: '/budget', icon: 'budget', roles: ['dept_manager', 'finance_approver'] },
  { label: 'Purchase Orders', to: '/purchase-orders', icon: 'po', roles: ['procurement_officer', 'admin'] },
  { label: 'Vendors', to: '/vendors', icon: 'vendors', roles: ['procurement_officer', 'admin'] },
  { label: 'Quotations', to: '/quotations', icon: 'quotations', roles: ['employee', 'procurement_officer', 'admin'] },
  { label: 'Users', to: '/admin/users', icon: 'users', roles: ['admin'] },
  { label: 'Departments', to: '/admin/departments', icon: 'departments', roles: ['admin'] },
  { label: 'Audit Log', to: '/admin/audit', icon: 'audit', roles: ['admin'] },
  { label: 'System Health', to: '/admin/system', icon: 'health', roles: ['admin'] },
]

export const ROLE_HOME: Record<string, string> = {
  employee: '/dashboard',
  dept_manager: '/approvals',
  finance_approver: '/finance/approvals',
  procurement_officer: '/purchase-orders',
  admin: '/dashboard',
}

export default function Layout() {
  const { user, logout } = useAuth()
  const { theme, toggle } = useTheme()
  const location = useLocation()

  const items = useMemo(() => NAV_ITEMS.filter((i) => user && i.roles.includes(user.role)), [user])
  // Mobile bottom nav: first 5 items (Dashboard + most important per role)
  const mobileItems = items.slice(0, 5)

  const initials = (user?.full_name ?? '?').split(/\s+/).map((p) => p[0]).join('').slice(0, 2).toUpperCase()

  return (
    <div className="app-shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <Link to={ROLE_HOME[user?.role ?? 'employee'] ?? '/dashboard'} className="brand" style={{ textDecoration: 'none' }}>
          <span className="brand-mark">P</span>
          <span>
            <span className="brand-name">ProcureFlow</span>
            <br />
            <span className="brand-sub">Enterprise Procurement</span>
          </span>
        </Link>
        <ul className="nav-list">
          {items.map((item) => (
            <li key={item.to} className={`nav-item ${location.pathname === item.to ? 'active' : ''}`}>
              <NavLink to={item.to} end={item.to === '/dashboard' || item.to === '/approvals' || item.to === '/finance/approvals' || item.to === '/budget' || item.to === '/purchase-orders' || item.to === '/vendors' || item.to === '/quotations' || item.to === '/admin/users' || item.to === '/admin/departments' || item.to === '/admin/audit' || item.to === '/admin/system'}>
                <Icon name={item.icon} />
                {item.label}
              </NavLink>
            </li>
          ))}
        </ul>
        <div className="sidebar-foot">
          <Button variant="ghost" size="sm" block onClick={logout} style={{ color: 'var(--sidebar-text)' }}>
            <Icon name="logout" size={15} /> Sign out
          </Button>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <span className="topbar-title">ProcureFlow</span>
          <div className="topbar-right">
            <button className="btn btn-secondary btn-sm" onClick={toggle} aria-label="Toggle theme" title="Toggle light/dark theme">
              <Icon name={theme === 'light' ? 'moon' : 'sun'} size={16} />
              {theme === 'light' ? 'Dark' : 'Light'}
            </button>
            <div className="user-chip" title={user?.email}>
              <span className="avatar">{initials}</span>
              <span className="user-meta">
                <span className="user-name">{user?.full_name}</span>
                <br />
                <span className="user-role">{roleLabel(user?.role ?? '')}</span>
              </span>
            </div>
          </div>
        </header>
        <main className="content" id="main-content">
          <Outlet />
        </main>
      </div>

      <nav className="bottom-nav" aria-label="Mobile navigation">
        {mobileItems.map((item) => (
          <NavLink key={item.to} to={item.to} end={true} className={location.pathname === item.to ? 'active' : ''}>
            <Icon name={item.icon} size={20} />
            {item.label.split(' ')[0]}
          </NavLink>
        ))}
      </nav>
    </div>
  )
}
