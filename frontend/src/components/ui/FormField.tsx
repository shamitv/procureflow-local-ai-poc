import { useId } from 'react'
import type { InputHTMLAttributes, SelectHTMLAttributes, TextareaHTMLAttributes, ReactNode } from 'react'

export function FieldLabel({ htmlFor, children }: { htmlFor?: string; children: ReactNode }) {
  if (!children) return null
  return <label htmlFor={htmlFor}>{children}</label>
}

export function TextInput({ label, error, hint, id, ...rest }: InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string; hint?: string }) {
  const autoId = useId()
  const inputId = id ?? autoId
  return (
    <div className="field">
      <FieldLabel htmlFor={inputId}>{label}</FieldLabel>
      <input id={inputId} aria-invalid={!!error} {...rest} />
      {hint && !error && <span className="hint">{hint}</span>}
      {error && <span className="error" role="alert">{error}</span>}
    </div>
  )
}

export function SelectInput({ label, error, hint, id, options, placeholder, ...rest }: SelectHTMLAttributes<HTMLSelectElement> & {
  label: string; error?: string; hint?: string; options: { value: string | number; label: string }[]; placeholder?: string
}) {
  const autoId = useId()
  const selectId = id ?? autoId
  return (
    <div className="field">
      <FieldLabel htmlFor={selectId}>{label}</FieldLabel>
      <select id={selectId} aria-invalid={!!error} {...rest}>
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => <option key={String(o.value)} value={o.value}>{o.label}</option>)}
      </select>
      {hint && !error && <span className="hint">{hint}</span>}
      {error && <span className="error" role="alert">{error}</span>}
    </div>
  )
}

export function TextArea({ label, error, hint, id, ...rest }: TextareaHTMLAttributes<HTMLTextAreaElement> & { label: string; error?: string; hint?: string }) {
  const autoId = useId()
  const areaId = id ?? autoId
  return (
    <div className="field">
      <FieldLabel htmlFor={areaId}>{label}</FieldLabel>
      <textarea id={areaId} aria-invalid={!!error} {...rest} />
      {hint && !error && <span className="hint">{hint}</span>}
      {error && <span className="error" role="alert">{error}</span>}
    </div>
  )
}
