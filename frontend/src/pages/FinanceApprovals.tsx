import ApprovalsQueue from './ApprovalsQueue'

export default function FinanceApprovals() {
  return <ApprovalsQueue status="pending_finance" title="Finance Approval Queue" subtitle="Over-threshold requests awaiting finance sign-off." />
}
