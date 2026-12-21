import { motion } from 'framer-motion'
import { Monitor, Moon, Sun } from 'lucide-react'

const MODES = [
  { id: 'light', icon: Sun, label: 'Light' },
  { id: 'system', icon: Monitor, label: 'System' },
  { id: 'dark', icon: Moon, label: 'Dark' },
]

export default function ThemeToggle({ theme, onChange }) {
  return (
    <div
      role="radiogroup"
      aria-label="Appearance"
      className="surface-subtle inline-flex items-center rounded-full p-0.5"
    >
      {MODES.map((m) => {
        const Icon = m.icon
        const active = theme === m.id
        return (
          <button
            key={m.id}
            type="button"
            role="radio"
            aria-checked={active}
            title={`${m.label} appearance`}
            onClick={() => onChange(m.id)}
            className="relative flex h-7 w-7 cursor-pointer items-center justify-center rounded-full transition-colors"
            style={{ color: active ? 'var(--ink-primary)' : 'var(--ink-tertiary)' }}
          >
            {active && (
              <motion.span
                layoutId="theme-pill"
                transition={{ type: 'spring', stiffness: 460, damping: 34 }}
                className="absolute inset-0 rounded-full"
                style={{
                  background: 'var(--bg-elevated)',
                  boxShadow: 'var(--shadow-pill)',
                }}
              />
            )}
            <Icon className="relative z-10 h-3.5 w-3.5" strokeWidth={2} />
          </button>
        )
      })}
    </div>
  )
}
