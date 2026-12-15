// The test users the backend accepts (TEST_USERS in src/api/auth.py).
// The role here is only a label: the real role comes back from the server after login.
export const IDENTITIES = [
  { userId: 'EMP001', name: 'John Smith', role: 'Analyst' },
  { userId: 'EMP009', name: 'Daniel Hall', role: 'Supervisor' },
]