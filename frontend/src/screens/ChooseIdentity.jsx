import { IDENTITIES } from '../api/identities'

function ChooseIdentity({ onChoose, busy, error }) {
  return (
    <div className="choose">
      <h1>Choose who you are</h1>
      <label htmlFor="identity-select">Pick a user to open the portal.</label>

      <select
        id="identity-select"
        value=""
        disabled={busy}
        onChange={(event) => onChoose(event.target.value)}
      >
        <option value="" disabled>{busy ? 'Signing in...' : 'Select a user'}</option>
        {IDENTITIES.map((person) => (
          <option key={person.userId} value={person.userId}>
            {person.name} · {person.userId} · {person.role}
          </option>
        ))}
      </select>

      {error
        ? <p className="hint error" role="alert">{error.message}</p>
        : <p className="hint">Nothing is sent to the API until you choose.</p>}
    </div>
  )
}

export default ChooseIdentity