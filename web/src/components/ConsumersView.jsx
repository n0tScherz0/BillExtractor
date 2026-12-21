import { Fragment, useMemo, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Search,
  Sun,
  Users,
  X,
} from 'lucide-react'
import { formatINR, formatMonth } from '../lib/format'

const FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'issues', label: 'Has Issues' },
  { id: 'solar', label: 'Solar' },
  { id: 'credit', label: 'In Credit' },
]

export default function ConsumersView({ consumers = [], onOpenConsumerBills, onInspectBill }) {
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')
  const [expanded, setExpanded] = useState(() =>
    consumers.length === 1 ? consumers[0].consumer_number : null
  )

  const filtered = useMemo(() => {
    const ql = query.trim().toLowerCase()
    return consumers.filter((c) => {
      const hasIssues =
        c.continuity_warnings.length > 0 ||
        c.gaps.length > 0 ||
        c.bills.some((b) => b.review_warning_count > 0)
      if (filter === 'issues' && !hasIssues) return false
      if (filter === 'solar' && !c.has_solar) return false
      if (filter === 'credit' && !c.is_credit_balance) return false
      if (!ql) return true
      return (
        c.consumer_name.toLowerCase().includes(ql) ||
        c.consumer_number.toLowerCase().includes(ql) ||
        (c.meter_no || '').toLowerCase().includes(ql) ||
        (c.address || '').toLowerCase().includes(ql)
      )
    })
  }, [consumers, query, filter])

  return (
    <div className="mx-auto max-w-[1180px] px-4 pb-16 pt-8 sm:px-6 sm:pt-10">
      <div>
        <h1
          className="tracking-tight-display text-[30px] font-semibold leading-tight sm:text-[36px]"
          style={{ color: 'var(--ink-primary)' }}
        >
          Customers
        </h1>
        <p className="mt-1 text-[14px]" style={{ color: 'var(--ink-secondary)' }}>
          Click any customer to check their billing timeline, missing months, and meter continuity.
        </p>
      </div>

      {/* Search & filter bar */}
      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 sm:max-w-md">
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2"
            style={{ color: 'var(--ink-tertiary)' }}
          />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search name, consumer no., meter no.…"
            className="surface-card w-full rounded-full py-2.5 pl-10 pr-9 text-[13.5px] outline-none transition-shadow focus:ring-2 focus:ring-[var(--accent)]/35"
            style={{ color: 'var(--ink-primary)' }}
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery('')}
              className="absolute right-3 top-1/2 -translate-y-1/2 cursor-pointer rounded-full p-0.5"
              style={{ color: 'var(--ink-tertiary)' }}
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>

        <div className="surface-subtle inline-flex self-start rounded-full p-0.5">
          {FILTERS.map((f) => {
            const active = filter === f.id
            return (
              <button
                key={f.id}
                type="button"
                onClick={() => setFilter(f.id)}
                className="relative cursor-pointer rounded-full px-3 py-1 text-[12px] font-medium"
                style={{ color: active ? 'var(--ink-primary)' : 'var(--ink-secondary)' }}
              >
                {active && (
                  <motion.span
                    layoutId="customer-filter-pill"
                    transition={{ type: 'spring', stiffness: 460, damping: 36 }}
                    className="absolute inset-0 rounded-full"
                    style={{ background: 'var(--bg-elevated)', boxShadow: 'var(--shadow-pill)' }}
                  />
                )}
                <span className="relative z-10">{f.label}</span>
              </button>
            )
          })}
        </div>
      </div>

      {/* Compact scalable table with expandable detail row */}
      <div className="surface-card mt-5 overflow-hidden rounded-[24px]">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center py-16 text-center">
            <Users className="mb-3 h-7 w-7" style={{ color: 'var(--ink-tertiary)' }} />
            <div className="text-[15px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
              {consumers.length === 0 ? 'No customers yet' : 'No matching customers'}
            </div>
            <div className="mt-1 text-[13px]" style={{ color: 'var(--ink-secondary)' }}>
              {consumers.length === 0
                ? 'Upload MSEDCL bills to see customer accounts and continuity checks.'
                : 'Try adjusting your search or filter.'}
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[740px] border-collapse text-left">
              <thead>
                <tr
                  className="border-b text-[11px] font-semibold uppercase tracking-wide"
                  style={{ borderColor: 'var(--hairline)', color: 'var(--ink-tertiary)' }}
                >
                  <th className="px-5 py-3">Customer</th>
                  <th className="px-4 py-3">Meter</th>
                  <th className="px-4 py-3 text-right">Bills</th>
                  <th className="px-4 py-3">Latest</th>
                  <th className="px-4 py-3 text-right">Balance / Payable</th>
                  <th className="px-4 py-3">Continuity</th>
                  <th className="w-9 px-3 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y" style={{ borderColor: 'var(--hairline)' }}>
                {filtered.map((c) => {
                  const isOpen = expanded === c.consumer_number
                  const allGood = c.continuity_warnings.length === 0 && c.gaps.length === 0
                  const months = [...c.bills].sort((a, b) =>
                    (a.bill_month || '').localeCompare(b.bill_month || '')
                  )

                  return (
                    <Fragment key={c.consumer_number}>
                      <tr
                        onClick={() => setExpanded(isOpen ? null : c.consumer_number)}
                        className="cursor-pointer transition-colors hover:bg-black/[0.025] dark:hover:bg-white/[0.035]"
                      >
                        <td className="px-5 py-3.5">
                          <div className="flex items-center gap-2">
                            <span className="truncate text-[13.5px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                              {c.consumer_name}
                            </span>
                            {c.has_solar && (
                              <span
                                title="Solar net meter"
                                className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full"
                                style={{ background: 'var(--solar-soft)', color: 'var(--solar)' }}
                              >
                                <Sun className="h-3 w-3" />
                              </span>
                            )}
                          </div>
                          <div className="tabular text-[12px]" style={{ color: 'var(--ink-secondary)' }}>
                            #{c.consumer_number}
                          </div>
                        </td>
                        <td className="tabular px-4 py-3.5 text-[12.5px]" style={{ color: 'var(--ink-secondary)' }}>
                          <div>{c.meter_no || '—'}</div>
                          {c.sanctioned_load_kw != null && (
                            <div className="text-[11px]" style={{ color: 'var(--ink-tertiary)' }}>
                              {c.sanctioned_load_kw} kW
                            </div>
                          )}
                        </td>
                        <td className="tabular px-4 py-3.5 text-right text-[13px] font-medium" style={{ color: 'var(--ink-primary)' }}>
                          {c.bill_count}
                        </td>
                        <td className="px-4 py-3.5 text-[13px]" style={{ color: 'var(--ink-secondary)' }}>
                          {formatMonth(c.latest_bill_month)}
                        </td>
                        <td className="tabular px-4 py-3.5 text-right">
                          <div
                            className="text-[13.5px] font-semibold"
                            style={{ color: c.is_credit_balance ? 'var(--green)' : 'var(--ink-primary)' }}
                          >
                            {c.is_credit_balance
                              ? `${formatINR(c.latest_credit_balance, { compact: true })} cr`
                              : formatINR(c.latest_net_payable)}
                          </div>
                        </td>
                        <td className="px-4 py-3.5">
                          <span
                            className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                            style={{
                              background: allGood ? 'var(--green-soft)' : 'var(--amber-soft)',
                              color: allGood ? 'var(--green)' : 'var(--amber)',
                            }}
                          >
                            {allGood ? <CheckCircle2 className="h-3 w-3" /> : <AlertTriangle className="h-3 w-3" />}
                            {allGood ? 'OK' : 'Check'}
                          </span>
                        </td>
                        <td className="px-3 py-3.5 text-right">
                          <ChevronDown
                            className={`ml-auto h-4 w-4 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`}
                            style={{ color: 'var(--ink-tertiary)' }}
                          />
                        </td>
                      </tr>

                      <AnimatePresence initial={false}>
                        {isOpen && (
                          <tr>
                            <td colSpan={7} className="p-0">
                              <motion.div
                                initial={{ opacity: 0, height: 0 }}
                                animate={{ opacity: 1, height: 'auto' }}
                                exit={{ opacity: 0, height: 0 }}
                                transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
                                className="overflow-hidden border-t"
                                style={{ borderColor: 'var(--hairline)', background: 'var(--bg-subtle)' }}
                              >
                                <div className="px-5 py-4">
                                  <div className="flex flex-wrap items-center justify-between gap-3">
                                    <div className="text-[12px]" style={{ color: 'var(--ink-secondary)' }}>
                                      {c.tariff_code || '—'}
                                      {c.address ? ` · ${c.address}` : ''}
                                    </div>
                                    <button
                                      type="button"
                                      onClick={(e) => {
                                        e.stopPropagation()
                                        onOpenConsumerBills(c.consumer_number)
                                      }}
                                      className="inline-flex cursor-pointer items-center gap-0.5 text-[12.5px] font-medium"
                                      style={{ color: 'var(--accent)' }}
                                    >
                                      Filter in Bills
                                      <ChevronRight className="h-3.5 w-3.5" />
                                    </button>
                                  </div>

                                  <div className="mt-3 flex flex-wrap gap-2">
                                    {months.map((b) => (
                                      <button
                                        key={b.key}
                                        type="button"
                                        onClick={(e) => {
                                          e.stopPropagation()
                                          onInspectBill(b.key)
                                        }}
                                        className="surface-card flex cursor-pointer items-center gap-2 rounded-xl px-3 py-1.5 text-left text-[12px] transition-transform hover:-translate-y-0.5"
                                      >
                                        <span
                                          className="h-2 w-2 rounded-full"
                                          style={{ background: b.review_warning_count > 0 ? 'var(--amber)' : 'var(--green)' }}
                                        />
                                        <span className="font-semibold" style={{ color: 'var(--ink-primary)' }}>
                                          {formatMonth(b.bill_month)}
                                        </span>
                                        <span className="tabular" style={{ color: 'var(--ink-tertiary)' }}>
                                          {formatINR(b.current_bill_total, { compact: true })}
                                        </span>
                                      </button>
                                    ))}
                                  </div>

                                  {!allGood && (
                                    <div
                                      className="mt-3 space-y-1 rounded-xl p-3 text-[12px]"
                                      style={{ background: 'var(--amber-soft)', color: 'var(--amber)' }}
                                    >
                                      {c.gaps.map((g, gi) => (
                                        <div key={gi} className="font-medium">
                                          Missing {g.missing_count} {g.missing_count === 1 ? 'month' : 'months'} between{' '}
                                          {formatMonth(g.from_month)} and {formatMonth(g.to_month)}.
                                        </div>
                                      ))}
                                      {c.continuity_warnings.map((w, wi) => (
                                        <div key={wi}>{w}</div>
                                      ))}
                                    </div>
                                  )}
                                </div>
                              </motion.div>
                            </td>
                          </tr>
                        )}
                      </AnimatePresence>
                    </Fragment>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="mt-3 px-1 text-[12px]" style={{ color: 'var(--ink-tertiary)' }}>
        Showing {filtered.length} of {consumers.length} {consumers.length === 1 ? 'customer' : 'customers'}
      </div>
    </div>
  )
}
