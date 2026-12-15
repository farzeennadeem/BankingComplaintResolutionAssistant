import { Navigate, Route, Routes, useNavigate } from 'react-router'

import ApprovalQueue from './screens/ApprovalQueue'
import ChooseIdentity from './screens/ChooseIdentity'
import Header from './components/Header'
import { IDENTITIES } from './api/identities'
import WorkQueue from './screens/WorkQueue'
import { login } from './api/client'
import { useState } from 'react'

function App() {
  const [user, setUser] = useState(null)     // null = nobody logged in
  const [busy, setBusy] = useState(false)    // true while the login call is running
  const [error, setError] = useState(null)   // the last login error, if any
  const navigate = useNavigate()

  async function handleChoose(userId) {
    setBusy(true)
    setError(null)
    try {
      const loggedIn = await login(userId)
      const person = IDENTITIES.find((p) => p.userId === userId)
      setUser({ ...loggedIn, name: person.name })   // role and token from the server, name from our list
      navigate('/queue')   // always start on the Work queue, whatever the last address was
    } catch (err) {
      setError(err)
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <Header user={user} onSwitch={() => setUser(null)} />
      <main>
        {user ? (
          <Routes>
            <Route path="/queue" element={<WorkQueue />} />
            <Route path="/approvals" element={<ApprovalQueue user={user} />} />
            <Route path="*" element={<Navigate to="/queue" replace />} />
          </Routes>
        ) : (
          <ChooseIdentity onChoose={handleChoose} busy={busy} error={error} />
        )}
      </main>
    </>
  )
}

export default App