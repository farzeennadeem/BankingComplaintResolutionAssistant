import { useEffect, useState } from 'react'

import ErrorMessage from '../components/ErrorMessage'
import { Link } from 'react-router'
import { apiCall } from '../api/client'

function ApprovalQueue({ user }) {
  const [pending, setPending] = useState(null)   // null = not loaded yet
  const [error, setError] = useState(null)

  useEffect(() => {
    let ignore = false   // becomes true if the person leaves before the reply arrives

    apiCall('/workflow/pending', { token: user.token })
      .then((data) => { if (!ignore) setPending(data.pending) })
      .catch((err) => { if (!ignore) setError(err) })

    return () => { ignore = true }
  }, [user.token])

  if (error) {
    const title = error.code === 'FORBIDDEN_ROLE'
      ? `You can't open the Approval queue as an ${user.role}.`
      : 'The Approval queue could not be loaded.'
    return (
      <>
        <h1>Approval queue</h1>
        <ErrorMessage title={title} error={error} />
        <Link to="/queue">← Back to the Work queue</Link>
      </>
    )
  }

  if (!pending) {
    return (
      <>
        <h1>Approval queue</h1>
        <p>Loading...</p>
      </>
    )
  }

  return (
    <>
      <h1>Approval queue</h1>
      <p>Requests waiting: {pending.length}</p>
    </>
  )
}

export default ApprovalQueue