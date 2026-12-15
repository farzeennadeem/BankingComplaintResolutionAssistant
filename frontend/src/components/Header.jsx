import { NavLink } from 'react-router'

function Header({ user, onSwitch }) {
  return (
    <header className="header">
      <span className="brand">Complaints Portal</span>

      {user && (
        <>
          <nav aria-label="Main">
            <NavLink to="/queue">Work queue</NavLink>
            {user.role === 'Supervisor' && <NavLink to="/approvals">Approval queue</NavLink>}
          </nav>

          <div className="identity">
            <span>{user.name} · {user.role}</span>
            <button type="button" className="switch" onClick={onSwitch}>Switch user</button>
          </div>
        </>
      )}
    </header>
  )
}

export default Header