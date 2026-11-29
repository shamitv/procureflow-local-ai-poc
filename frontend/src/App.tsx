import { Navigate, Route, Routes } from 'react-router-dom'
import { useAuth } from './store/AuthContext'
import Layout, { ROLE_HOME } from './components/Layout'
import RoleGuard from './components/RoleGuard'
import Login from './pages/Login'
import NotFound from './pages/NotFound'
import Dashboard from './pages/Dashboard'
import RequestList from './pages/RequestList'
import RequestNew from './pages/RequestNew'
import RequestDetail from './pages/RequestDetail'
import ApprovalsQueue from './pages/ApprovalsQueue'
import FinanceApprovals from './pages/FinanceApprovals'
import BudgetUtilization from './pages/BudgetUtilization'
import PurchaseOrders from './pages/PurchaseOrders'
import Vendors from './pages/Vendors'
import Quotations from './pages/Quotations'
import AdminUsers from './pages/AdminUsers'
import AdminDepartments from './pages/AdminDepartments'
import AuditLogs from './pages/AuditLogs'
import SystemHealth from './pages/SystemHealth'
import { LoadingInline } from './components/ui/Spinner'

function ProtectedRoute() {
  const { user, loading } = useAuth()
  if (loading) return <div className="login-shell"><LoadingInline label="Restoring session…" /></div>
  if (!user) return <Navigate to="/login" replace />
  return <Layout />
}

function HomeRedirect() {
  const { user, loading } = useAuth()
  if (loading) return <div className="login-shell"><LoadingInline label="Restoring session…" /></div>
  if (!user) return <Navigate to="/login" replace />
  return <Navigate to={ROLE_HOME[user.role] ?? '/dashboard'} replace />
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={<HomeRedirect />} />
      <Route element={<ProtectedRoute />}>
        <Route path="/dashboard" element={<RoleGuard roles={['employee', 'dept_manager', 'finance_approver', 'procurement_officer', 'admin']}><Dashboard /></RoleGuard>} />
        <Route path="/requests" element={<RoleGuard roles={['employee', 'dept_manager', 'finance_approver', 'procurement_officer', 'admin']}><RequestList /></RoleGuard>} />
        <Route path="/requests/new" element={<RoleGuard roles={['employee']}><RequestNew /></RoleGuard>} />
        <Route path="/requests/:requestId" element={<RoleGuard roles={['employee', 'dept_manager', 'finance_approver', 'procurement_officer', 'admin']}><RequestDetail /></RoleGuard>} />
        <Route path="/approvals" element={<RoleGuard roles={['dept_manager']}><ApprovalsQueue /></RoleGuard>} />
        <Route path="/finance/approvals" element={<RoleGuard roles={['finance_approver']}><FinanceApprovals /></RoleGuard>} />
        <Route path="/budget" element={<RoleGuard roles={['dept_manager', 'finance_approver']}><BudgetUtilization /></RoleGuard>} />
        <Route path="/purchase-orders" element={<RoleGuard roles={['procurement_officer', 'admin']}><PurchaseOrders /></RoleGuard>} />
        <Route path="/vendors" element={<RoleGuard roles={['procurement_officer', 'admin']}><Vendors /></RoleGuard>} />
        <Route path="/quotations" element={<RoleGuard roles={['employee', 'procurement_officer', 'admin']}><Quotations /></RoleGuard>} />
        <Route path="/admin/users" element={<RoleGuard roles={['admin']}><AdminUsers /></RoleGuard>} />
        <Route path="/admin/departments" element={<RoleGuard roles={['admin']}><AdminDepartments /></RoleGuard>} />
        <Route path="/admin/audit" element={<RoleGuard roles={['admin']}><AuditLogs /></RoleGuard>} />
        <Route path="/admin/system" element={<RoleGuard roles={['admin']}><SystemHealth /></RoleGuard>} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
