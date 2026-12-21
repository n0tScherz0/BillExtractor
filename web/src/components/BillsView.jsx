import { useEffect, useMemo, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import {
  AlertTriangle,
  ChevronRight,
  FilePlus2,
  Leaf,
  ReceiptText,
  Search,
  X,
} from 'lucide-react'
import { formatDate, formatINR, formatMonth } from '../lib/format'

const STATUS_FILTERS = [
  { id: 'all', label: 'All' },
  { id: 'clean', label: 'Clean' },
  { id: 'credit', label: 'Credit' },
  { id: 'review', label: 'Review' },
]

export default function BillsView({
  bills,
  consumers = [],
  initialConsumer = '',
  onConsumerChange,
  onInspectBill,
  onAddClick,
}) {
  const [query, setQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
  const [typeFilter, setTypeFilter] = useState('all')
  const searchRef = useRef(null)

  useEffect(() => {
    const onKey = (e) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        searchRef.current?.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const filtered = useMemo(() => {
    const ql = query.trim().toLowerCase()
    return (bills || []).filter((b) => {
      if (initialConsumer && b.consumer_number !== initialConsumer) return false
      if (typeFilter !== 'all' && b.bill_type !== typeFilter) return false
      if (statusFilter === 'credit' && !b.is_credit_balance) return false
      if (statusFilter === 'clean' && b.review_warning_count > 0) return false
      if (statusFilter === 'review' && b.review_warning_count === 0) return false
      if (!ql) return true
      return (
        b.consumer_name.toLowerCase().includes(ql) ||
        b.consumer_number.toLowerCase().includes(ql) ||
        b.bill_no.toLowerCase().includes(ql) ||
        b.meter_no.toLowerCase().includes(ql) ||
        b.source_file.toLowerCase().includes(ql) ||
        formatMonth(b.bill_month, true).toLowerCase().includes(ql)
      )
    })
  }, [bills, query, statusFilter, typeFilter, initialConsumer])

  return (
    <div className="mx-auto max-w-[1180px] px-4 pb-16 pt-8 sm:px-6 sm:pt-10">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <h1
            className="tracking-tight-display text-[30px] font-semibold leading-tight sm:text-[36px]"
            style={{ color: 'var(--ink-primary)' }}
          >
            Bills
          </h1>
          <p className="mt-1 text-[14px]" style={{ color: 'var(--ink-secondary)' }}>
            Search across all customers and click any bill to verify against the original PDF.
          </p>
        </div>

        <button
          type="button"
          onClick={onAddClick}
          className="inline-flex cursor-pointer items-center gap-1.5 self-start rounded-full px-4 py-2 text-[13px] font-medium text-white sm:self-auto"
          style={{ background: 'var(--accent)' }}
        >
          <FilePlus2 className="h-4 w-4" />
          Add PDFs
        </button>
      </div>

      {/* Filter bar */}
      <div className="mt-6 flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <div className="relative flex-1 lg:max-w-md">
          <Search
            className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2"
            style={{ color: 'var(--ink-tertiary)' }}
          />
          <input
            ref={searchRef}
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search customer, bill no., meter, month… (Ctrl+K)"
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

        <div className="flex flex-wrap items-center gap-2">
          {consumers.length > 1 && (
            <select
              value={initialConsumer}
              onChange={(e) => onConsumerChange(e.target.value)}
              aria-label="Filter by customer"
              className="surface-subtle max-w-[210px] cursor-pointer truncate rounded-full px-3.5 py-1.5 text-[12px] font-medium outline-none"
              style={{ color: 'var(--ink-primary)' }}
            >
              <option value="">All Customers ({consumers.length})</option>
              {consumers.map((c) => (
                <option key={c.consumer_number} value={c.consumer_number}>
                  {c.consumer_name} ({c.consumer_number})
                </option>
              ))}
            </select>
          )}

          {consumers.length === 1 && initialConsumer && (
            <button
              type="button"
              onClick={() => onConsumerChange('')}
              className="inline-flex cursor-pointer items-center gap-1 rounded-full px-3 py-1.5 text-[12px] font-medium"
              style={{ background: 'var(--accent-soft)', color: 'var(--accent)' }}
            >
              {initialConsumer}
              <X className="h-3.5 w-3.5" />
            </button>
          )}

          <div className="surface-subtle inline-flex rounded-full p-0.5">
            {STATUS_FILTERS.map((f) => {
              const active = statusFilter === f.id
              return (
                <button
                  key={f.id}
                  type="button"
                  onClick={() => setStatusFilter(f.id)}
                  className="relative cursor-pointer rounded-full px-3 py-1 text-[12px] font-medium"
                  style={{ color: active ? 'var(--ink-primary)' : 'var(--ink-secondary)' }}
                >
                  {active && (
                    <motion.span
                      layoutId="bill-status-pill"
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

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            aria-label="Bill type"
            className="surface-subtle cursor-pointer rounded-full px-3.5 py-1.5 text-[12px] font-medium outline-none"
            style={{ color: 'var(--ink-primary)' }}
          >
            <option value="all">All Types</option>
            <option value="type1">Type 1</option>
            <option value="type2">Type 2</option>
          </select>
        </div>
      </div>

      {/* Table */}
      <div className="surface-card mt-5 overflow-hidden rounded-[24px]">
        {filtered.length === 0 ? (
          <div className="flex flex-col items-center py-16 text-center">
            <ReceiptText className="mb-3 h-7 w-7" style={{ color: 'var(--ink-tertiary)' }} />
            <div className="text-[15px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
              No matching bills
            </div>
            <div className="mt-1 text-[13px]" style={{ color: 'var(--ink-secondary)' }}>
              Adjust your search or filters, or add new PDFs.
            </div>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[700px] border-collapse text-left">
              <thead>
                <tr
                  className="border-b text-[11px] font-semibold uppercase tracking-wide"
                  style={{ borderColor: 'var(--hairline)', color: 'var(--ink-tertiary)' }}
                >
                  <th className="px-5 py-3">Customer</th>
                  <th className="px-4 py-3">Month</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3 text-right">Charges</th>
                  <th className="px-4 py-3 text-right">Payable</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="w-9 px-3 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y" style={{ borderColor: 'var(--hairline)' }}>
                {filtered.map((bill) => (
                  <tr
                    key={bill.key}
                    onClick={() => onInspectBill(bill.key)}
                    className="group cursor-pointer transition-colors hover:bg-black/[0.025] dark:hover:bg-white/[0.035]"
                  >
                    <td className="px-5 py-3">
                      <div className="truncate text-[13.5px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                        {bill.consumer_name}
                      </div>
                      <div className="tabular truncate text-[12px]" style={{ color: 'var(--ink-secondary)' }}>
                        {bill.consumer_number} · #{bill.bill_no || '—'}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="text-[13px] font-medium" style={{ color: 'var(--ink-primary)' }}>
                        {formatMonth(bill.bill_month)}
                      </div>
                      <div className="tabular text-[11.5px]" style={{ color: 'var(--ink-tertiary)' }}>
                        {formatDate(bill.bill_date)}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className="inline-flex rounded-full px-2 py-0.5 text-[11px] font-medium"
                        style={{ background: 'var(--bg-subtle)', color: 'var(--ink-secondary)' }}
                      >
                        {bill.bill_type === 'type1' ? 'Type 1' : 'Type 2'}
                      </span>
                    </td>
                    <td className="tabular px-4 py-3 text-right text-[13px]" style={{ color: 'var(--ink-secondary)' }}>
                      {formatINR(bill.current_bill_total)}
                    </td>
                    <td className="tabular px-4 py-3 text-right text-[13.5px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                      {formatINR(bill.net_bill_amount)}
                    </td>
                    <td className="px-4 py-3">
                      {bill.review_warning_count > 0 ? (
                        <span
                          className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                          style={{ background: 'var(--amber-soft)', color: 'var(--amber)' }}
                        >
                          <AlertTriangle className="h-3 w-3" />
                          Review
                        </span>
                      ) : bill.is_credit_balance ? (
                        <span
                          className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                          style={{ background: 'var(--green-soft)', color: 'var(--green)' }}
                        >
                          <Leaf className="h-3 w-3" />
                          Credit
                        </span>
                      ) : (
                        <span
                          className="inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                          style={{ background: 'var(--green-soft)', color: 'var(--green)' }}
                        >
                          Clean
                        </span>
                      )}
                    </td>
                    <td className="px-3 py-3 text-right">
                      <ChevronRight
                        className="ml-auto h-4 w-4 transition-transform group-hover:translate-x-0.5"
                        style={{ color: 'var(--ink-tertiary)' }}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="mt-3 px-1 text-[12px]" style={{ color: 'var(--ink-tertiary)' }}>
        Showing {filtered.length} of {bills?.length || 0} bills
      </div>
    </div>
  )
}
