import { statusLabel } from '../../lib/format'

export default function Badge({ status }: { status: string }) {
  return <span className={`badge badge-${status}`}>{statusLabel(status)}</span>
}
