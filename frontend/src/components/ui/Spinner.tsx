export default function Spinner() {
  return <div className="spinner" role="status" aria-label="Loading" />
}

export function LoadingInline({ label = 'Loading…' }: { label?: string }) {
  return <div className="loading-inline"><div className="spinner" /><span>{label}</span></div>
}
