import { useState } from 'react'
import { LoginField, LoginShell } from './LoginShell'

const MIN_STAFF_PASSWORD_LENGTH = 8
const MAX_STAFF_PASSWORD_LENGTH = 128
const PASSWORD_LENGTH_MESSAGE = 'Password must contain between 8 and 128 characters.'

export function StaffLoginPage({ error, loading, branding, onSubmit, onBack }) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [validationError, setValidationError] = useState('')

  const submit = () => {
    const length = Array.from(password).length
    if (length < MIN_STAFF_PASSWORD_LENGTH || length > MAX_STAFF_PASSWORD_LENGTH) {
      setValidationError(PASSWORD_LENGTH_MESSAGE)
      return
    }
    setValidationError('')
    onSubmit({ email: email.trim(), password })
  }

  const changePassword = (value) => {
    setPassword(value)
    setValidationError('')
  }

  return (
    <LoginShell
      kind="staff"
      branding={branding}
      title="Staff Login"
      subtitle="Access your CBT staff account"
      error={validationError ? '' : error}
      loading={loading}
      onBack={onBack}
      onSubmit={submit}
    >
      <LoginField
        label="Email Address"
        name="staff_email"
        type="email"
        autoComplete="off"
        value={email}
        onChange={setEmail}
        placeholder="you@school.edu.ng"
      />
      <LoginField
        label="Password"
        name="staff_password"
        type="password"
        autoComplete="new-password"
        value={password}
        onChange={changePassword}
        description="8–128 characters"
        validationError={validationError}
        placeholder="Enter your password"
      />
    </LoginShell>
  )
}
