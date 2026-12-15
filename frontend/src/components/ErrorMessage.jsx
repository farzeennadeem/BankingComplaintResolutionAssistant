function ErrorMessage({ title, error }) {
  return (
    <div className="banner banner-error" role="alert">
      <strong>{title}</strong>
      <p>{error.message} (code: {error.code})</p>
      {error.correlationId && (
        <p className="reference">Correlation ID: <code>{error.correlationId}</code></p>
      )}
    </div>
  )
}

export default ErrorMessage