import { Link } from 'react-router-dom'
import EmptyState from '../components/ui/EmptyState'
import Button from '../components/ui/Button'

export default function NotFound() {
  return (
    <div className="card card-pad">
      <EmptyState title="Page not found" message="The page you are looking for does not exist or has been moved." action={<Link to="/dashboard"><Button variant="secondary" size="sm">Go to dashboard</Button></Link>} />
    </div>
  )
}
