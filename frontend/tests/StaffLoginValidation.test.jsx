import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { StaffLoginPage } from '../src/features/auth/StaffLoginPage'
import { StudentLoginPage } from '../src/features/auth/StudentLoginPage'

function renderLogin(Page, identityLabel, identity) {
  const onSubmit = vi.fn()
  render(
    <Page
      error=""
      loading={false}
      branding={{ school_name: 'Test School' }}
      onBack={vi.fn()}
      onSubmit={onSubmit}
    />,
  )
  fireEvent.change(screen.getByLabelText(identityLabel), { target: { value: identity } })
  const passwordInput = screen.getByLabelText(/^password$/i)
  const submit = (password) => {
    fireEvent.change(passwordInput, { target: { value: password } })
    fireEvent.click(screen.getByRole('button', { name: 'Sign In' }))
  }
  return { onSubmit, passwordInput, submit }
}

describe('staff login password contract', () => {
  it.each(['a'.repeat(7), 'a'.repeat(129)])('rejects passwords outside the accepted length before calling the API', (password) => {
    const { onSubmit, passwordInput, submit } = renderLogin(StaffLoginPage, /email address/i, 'teacher@example.com')
    submit(password)
    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByRole('alert')).toHaveTextContent('Password must contain between 8 and 128 characters.')
    expect(passwordInput).toHaveAccessibleDescription(/Password must contain between 8 and 128 characters\./)
    expect(passwordInput).toHaveAttribute('aria-invalid', 'true')
    expect(passwordInput).toHaveValue(password)
  })

  it.each(['a'.repeat(8), 'a'.repeat(128), '🔑'.repeat(8), '  secret123  '])('submits valid passwords without changing their contents', (password) => {
    const { onSubmit, submit } = renderLogin(StaffLoginPage, /email address/i, 'teacher@example.com')
    submit(password)
    expect(onSubmit).toHaveBeenCalledOnce()
    expect(onSubmit).toHaveBeenCalledWith({ email: 'teacher@example.com', password })
  })

  it('clears the local validation error when the user corrects the password', () => {
    const { onSubmit, passwordInput, submit } = renderLogin(StaffLoginPage, /email address/i, 'teacher@example.com')
    expect(passwordInput).toHaveAccessibleDescription('8–128 characters')
    submit('short')
    fireEvent.change(passwordInput, { target: { value: 'valid123' } })
    expect(screen.queryByText('Password must contain between 8 and 128 characters.')).not.toBeInTheDocument()
    expect(passwordInput).not.toHaveAttribute('aria-invalid')
    fireEvent.click(screen.getByRole('button', { name: 'Sign In' }))
    expect(onSubmit).toHaveBeenCalledWith({ email: 'teacher@example.com', password: 'valid123' })
  })
})

describe('student login password contract', () => {
  it('does not apply staff password length restrictions to students', () => {
    const { onSubmit, passwordInput, submit } = renderLogin(StudentLoginPage, /admission number/i, 'JSS1/2026/101')
    expect(passwordInput).not.toHaveAttribute('aria-describedby')
    submit('1234')
    expect(onSubmit).toHaveBeenCalledWith({ admissionNumber: 'JSS1/2026/101', password: '1234' })
  })
})
