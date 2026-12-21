import { motion } from 'framer-motion'
import { FileSpreadsheet, Home, Plus, ReceiptText, Users, Zap } from 'lucide-react'
import ThemeToggle from './ThemeToggle'

const NAV_ITEMS = [
  { id: 'overview', label: 'Home', icon: Home },
  { id: 'bills', label: 'Bills', icon: ReceiptText },
  { id: 'consumers', label: 'Customers', icon: Users },
  { id: 'export', label: 'Export', icon: FileSpreadsheet },
]

export default function Header({
  activeTab,
  onTabChange,
  onAddClick,
  theme,
  onThemeChange,
  billCount = 0,
  customerCount = 0,
}) {
  return (
    <header className="sticky top-0 z-40 px-4 pt-3 sm:px-6">
      <div
        className="glass-chrome mx-auto flex max-w-[1180px] items-center justify-between gap-3 rounded-2xl border px-3.5 py-2 sm:px-5"
        style={{ boxShadow: 'var(--shadow-card)' }}
      >
        {/* Brand */}
        <button
          type="button"
          onClick={() => onTabChange('overview')}
          className="flex cursor-pointer items-center gap-2.5 text-left"
        >
          <span
            className="flex h-8 w-8 items-center justify-center rounded-[10px] text-white"
            style={{
              background: 'linear-gradient(145deg, #0077ed 0%, #0051b3 100%)',
              boxShadow: '0 2px 8px rgba(0, 113, 227, 0.25)',
            }}
          >
            <Zap className="h-4 w-4" strokeWidth={2.4} fill="currentColor" />
          </span>
          <span className="text-[14.5px] font-semibold tracking-tight" style={{ color: 'var(--ink-primary)' }}>
            Bill Studio
          </span>
        </button>

        {/* Segmented navigation */}
        <nav
          aria-label="Primary"
          className="surface-subtle hidden items-center rounded-full p-1 md:flex"
        >
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const active = activeTab === item.id
            const badge = item.id === 'bills' ? billCount : item.id === 'consumers' ? customerCount : 0
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onTabChange(item.id)}
                className="relative flex cursor-pointer items-center gap-1.5 rounded-full px-4 py-1.5 text-[13px] font-medium transition-colors"
                style={{ color: active ? 'var(--ink-primary)' : 'var(--ink-secondary)' }}
              >
                {active && (
                  <motion.span
                    layoutId="nav-active-pill"
                    transition={{ type: 'spring', stiffness: 460, damping: 36 }}
                    className="absolute inset-0 rounded-full"
                    style={{
                      background: 'var(--bg-elevated)',
                      boxShadow: 'var(--shadow-pill)',
                    }}
                  />
                )}
                <Icon className="relative z-10 h-3.5 w-3.5" strokeWidth={2} />
                <span className="relative z-10">{item.label}</span>
                {badge > 0 && (
                  <span
                    className="tabular relative z-10 ml-0.5 text-[11px] font-medium"
                    style={{ color: active ? 'var(--ink-secondary)' : 'var(--ink-tertiary)' }}
                  >
                    {badge}
                  </span>
                )}
              </button>
            )
          })}
        </nav>

        {/* Right controls */}
        <div className="flex items-center gap-2">
          <ThemeToggle theme={theme} onChange={onThemeChange} />
          <motion.button
            type="button"
            whileTap={{ scale: 0.96 }}
            onClick={onAddClick}
            className="inline-flex cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[13px] font-medium text-white transition-colors"
            style={{ background: 'var(--accent)' }}
            onMouseEnter={(e) => (e.currentTarget.style.background = 'var(--accent-hover)')}
            onMouseLeave={(e) => (e.currentTarget.style.background = 'var(--accent)')}
          >
            <Plus className="h-4 w-4" strokeWidth={2.4} />
            <span className="hidden sm:inline">Add Bills</span>
          </motion.button>
        </div>
      </div>

      {/* Mobile nav */}
      <nav
        aria-label="Primary mobile"
        className="surface-subtle mx-auto mt-2 flex max-w-[1180px] items-center justify-between rounded-full p-1 md:hidden"
      >
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          const active = activeTab === item.id
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => onTabChange(item.id)}
              className="relative flex flex-1 cursor-pointer items-center justify-center gap-1 rounded-full px-2 py-1.5 text-[12px] font-medium"
              style={{ color: active ? 'var(--ink-primary)' : 'var(--ink-secondary)' }}
            >
              {active && (
                <motion.span
                  layoutId="nav-mobile-pill"
                  transition={{ type: 'spring', stiffness: 460, damping: 36 }}
                  className="absolute inset-0 rounded-full"
                  style={{ background: 'var(--bg-elevated)', boxShadow: 'var(--shadow-pill)' }}
                />
              )}
              <Icon className="relative z-10 h-3.5 w-3.5" strokeWidth={2} />
              <span className="relative z-10">{item.label}</span>
            </button>
          )
        })}
      </nav>
    </header>
  )
}
