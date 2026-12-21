import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertTriangle,
  Check,
  ChevronLeft,
  ChevronRight,
  Columns2,
  Copy,
  FileText,
  Gauge,
  Leaf,
  Loader2,
  Sun,
  Table2,
  Trash2,
  X,
  ZoomIn,
  ZoomOut,
} from 'lucide-react'
import { api } from '../lib/api'
import { formatDate, formatINR, formatMonth, formatNumber, formatUnits, titleCase } from '../lib/format'

const TABS = [
  { id: 'summary', label: 'Summary' },
  { id: 'details', label: 'Details' },
  { id: 'tables', label: 'Tables' },
  { id: 'pdf', label: 'Original PDF' },
  { id: 'split', label: 'Side-by-Side', icon: Columns2 },
]

function renderFieldValue(val) {
  if (val === null || val === undefined || val === '') return '—'
  if (typeof val === 'object') {
    return Object.entries(val)
      .map(([k, v]) => `${titleCase(k)}: ${v}`)
      .join(' · ')
  }
  return String(val)
}

function CopyButton({ value }) {
  const [copied, setCopied] = useState(false)
  if (!value || value === '—') return null
  return (
    <button
      type="button"
      title="Copy value"
      onClick={() => {
        navigator.clipboard?.writeText(String(value))
        setCopied(true)
        setTimeout(() => setCopied(false), 1400)
      }}
      className="cursor-pointer rounded-md p-1 opacity-0 transition-opacity group-hover:opacity-100"
      style={{ color: copied ? 'var(--green)' : 'var(--ink-tertiary)' }}
    >
      {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
    </button>
  )
}

function PdfViewer({ billKey, pageCount = 2, hasPdf, compact = false }) {
  const [pageIdx, setPageIdx] = useState(0)
  const [zoom, setZoom] = useState(1)

  useEffect(() => {
    setPageIdx(0)
    setZoom(1)
  }, [billKey])

  if (!hasPdf) {
    return (
      <div className="surface-subtle flex flex-col items-center justify-center rounded-2xl p-10 text-center">
        <FileText className="mb-3 h-8 w-8" style={{ color: 'var(--ink-tertiary)' }} />
        <div className="text-[14px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
          Original PDF unavailable
        </div>
        <p className="mt-1 max-w-xs text-[12.5px]" style={{ color: 'var(--ink-secondary)' }}>
          Re-upload this PDF or keep it in your Bills folder to view page previews.
        </p>
      </div>
    )
  }

  return (
    <div className="flex h-full flex-col">
      <div
        className="surface-subtle mb-3 flex flex-wrap items-center justify-between gap-2 rounded-full px-3 py-1.5"
      >
        <div className="flex items-center gap-1">
          <button
            type="button"
            disabled={pageIdx <= 0}
            onClick={() => setPageIdx((p) => Math.max(0, p - 1))}
            className="cursor-pointer rounded-full p-1 disabled:cursor-not-allowed disabled:opacity-35"
            style={{ color: 'var(--ink-primary)' }}
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <span className="tabular px-1.5 text-[12px] font-medium" style={{ color: 'var(--ink-primary)' }}>
            Page {pageIdx + 1} of {pageCount}
          </span>
          <button
            type="button"
            disabled={pageIdx >= pageCount - 1}
            onClick={() => setPageIdx((p) => Math.min(pageCount - 1, p + 1))}
            className="cursor-pointer rounded-full p-1 disabled:cursor-not-allowed disabled:opacity-35"
            style={{ color: 'var(--ink-primary)' }}
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>

        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setZoom((z) => Math.max(0.75, +(z - 0.25).toFixed(2)))}
            className="cursor-pointer rounded-full p-1"
            style={{ color: 'var(--ink-secondary)' }}
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <span className="tabular w-11 text-center text-[11.5px] font-medium" style={{ color: 'var(--ink-secondary)' }}>
            {Math.round(zoom * 100)}%
          </span>
          <button
            type="button"
            onClick={() => setZoom((z) => Math.min(2.25, +(z + 0.25).toFixed(2)))}
            className="cursor-pointer rounded-full p-1"
            style={{ color: 'var(--ink-secondary)' }}
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      <div
        className={`surface-subtle flex-1 overflow-auto rounded-2xl p-3 ${compact ? 'max-h-[68vh]' : 'max-h-[70vh]'}`}
      >
        <div className="mx-auto flex justify-center">
          <img
            src={api.pdfPageUrl(billKey, pageIdx, zoom > 1.25 ? 200 : 150)}
            alt={`Bill page ${pageIdx + 1}`}
            className="rounded-xl bg-white shadow-md transition-all duration-150"
            style={{ width: `${zoom * 100}%`, maxWidth: 'none' }}
          />
        </div>
      </div>
    </div>
  )
}

export default function BillInspector({ billKey, onClose, onDeleted }) {
  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('summary')
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [deleting, setDeleting] = useState(false)

  useEffect(() => {
    if (!billKey) return
    setLoading(true)
    setError(null)
    setConfirmDelete(false)
    setTab('summary')
    api
      .billDetail(billKey)
      .then((res) => setDetail(res))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [billKey])

  useEffect(() => {
    if (!billKey) return
    const onKey = (e) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [billKey, onClose])

  const handleDelete = async () => {
    setDeleting(true)
    try {
      await api.deleteBill(billKey)
      onDeleted(billKey)
    } catch (err) {
      setError(err.message)
      setDeleting(false)
    }
  }

  const s = detail?.summary
  const meterReadings = detail?.meter_readings || {}
  const meterChannels = Object.entries(meterReadings)

  return (
    <AnimatePresence>
      {billKey && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.18 }}
          onClick={onClose}
          className="fixed inset-0 z-50 flex justify-end bg-black/30 backdrop-blur-[6px]"
        >
          <motion.aside
            initial={{ x: '100%' }}
            animate={{ x: 0 }}
            exit={{ x: '100%' }}
            transition={{ type: 'spring', stiffness: 360, damping: 36 }}
            onClick={(e) => e.stopPropagation()}
            className={`glass-strong flex h-full w-full flex-col border-l ${
              tab === 'split' ? 'max-w-[1180px]' : 'max-w-[780px]'
            } transition-[max-width] duration-300`}
            style={{ borderColor: 'var(--hairline-strong)', boxShadow: 'var(--shadow-elevated)' }}
          >
            {/* Header */}
            <div className="border-b px-5 pb-4 pt-5 sm:px-6" style={{ borderColor: 'var(--hairline)' }}>
              <div className="flex items-start justify-between gap-4">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className="rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                      style={{ background: 'var(--accent-soft)', color: 'var(--accent)' }}
                    >
                      {s?.bill_type === 'type2' ? 'Type 2 · English' : 'Type 1 · Marathi'}
                    </span>
                    {s?.is_credit_balance && (
                      <span
                        className="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                        style={{ background: 'var(--green-soft)', color: 'var(--green)' }}
                      >
                        <Leaf className="h-3 w-3" />
                        Credit balance
                      </span>
                    )}
                  </div>
                  <h2
                    className="tracking-tight-head mt-2 truncate text-[22px] font-semibold"
                    style={{ color: 'var(--ink-primary)' }}
                  >
                    {s?.consumer_name || 'Loading bill…'}
                  </h2>
                  {s && (
                    <div className="tabular mt-0.5 text-[12.5px]" style={{ color: 'var(--ink-secondary)' }}>
                      {formatMonth(s.bill_month, true)} · Consumer {s.consumer_number} · Bill #{s.bill_no || '—'}
                    </div>
                  )}
                </div>

                <div className="flex shrink-0 items-center gap-1.5">
                  {s && !confirmDelete && (
                    <button
                      type="button"
                      title="Delete bill"
                      onClick={() => setConfirmDelete(true)}
                      className="cursor-pointer rounded-full p-2 transition-colors hover:bg-black/5 dark:hover:bg-white/10"
                      style={{ color: 'var(--ink-tertiary)' }}
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                  <button
                    type="button"
                    aria-label="Close inspector"
                    onClick={onClose}
                    className="cursor-pointer rounded-full p-2 transition-colors"
                    style={{ background: 'var(--bg-subtle)', color: 'var(--ink-primary)' }}
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              </div>

              {/* Inline delete confirmation */}
              <AnimatePresence>
                {confirmDelete && (
                  <motion.div
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: 'auto' }}
                    exit={{ opacity: 0, height: 0 }}
                    className="mt-3 overflow-hidden"
                  >
                    <div
                      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl px-4 py-2.5 text-[13px]"
                      style={{ background: 'var(--danger-soft)', color: 'var(--danger)' }}
                    >
                      <span className="font-medium">Remove this bill from the store and rebuild Excel?</span>
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => setConfirmDelete(false)}
                          className="cursor-pointer rounded-full px-3 py-1 text-[12px] font-medium"
                          style={{ background: 'var(--bg-elevated)', color: 'var(--ink-primary)' }}
                        >
                          Cancel
                        </button>
                        <button
                          type="button"
                          disabled={deleting}
                          onClick={handleDelete}
                          className="cursor-pointer rounded-full px-3 py-1 text-[12px] font-semibold text-white"
                          style={{ background: 'var(--danger)' }}
                        >
                          {deleting ? 'Removing…' : 'Remove'}
                        </button>
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              {/* Sheet tabs */}
              <div className="mt-4 flex gap-1 overflow-x-auto pb-0.5">
                {TABS.map((t) => {
                  const Icon = t.icon
                  const active = tab === t.id
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => setTab(t.id)}
                      className={`relative inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[12.5px] font-medium ${
                        t.id === 'split' ? 'hidden md:inline-flex' : ''
                      }`}
                      style={{ color: active ? 'var(--ink-primary)' : 'var(--ink-secondary)' }}
                    >
                      {active && (
                        <motion.span
                          layoutId="inspector-tab-pill"
                          transition={{ type: 'spring', stiffness: 450, damping: 34 }}
                          className="absolute inset-0 rounded-full"
                          style={{ background: 'var(--bg-elevated)', boxShadow: 'var(--shadow-pill)' }}
                        />
                      )}
                      {Icon && <Icon className="relative z-10 h-3.5 w-3.5" />}
                      <span className="relative z-10">{t.label}</span>
                    </button>
                  )
                })}
              </div>
            </div>

            {/* Body */}
            <div className="flex-1 overflow-y-auto p-5 sm:p-6">
              {loading ? (
                <div className="flex h-60 items-center justify-center">
                  <Loader2 className="h-6 w-6 animate-spin" style={{ color: 'var(--accent)' }} />
                </div>
              ) : error ? (
                <div className="rounded-2xl p-5 text-[13.5px]" style={{ background: 'var(--danger-soft)', color: 'var(--danger)' }}>
                  {error}
                </div>
              ) : detail ? (
                <>
                  {tab === 'summary' && (
                    <div className="space-y-5">
                      {/* Key amounts strip */}
                      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                        <div className="surface-card rounded-2xl p-4">
                          <div className="text-[11.5px] font-medium" style={{ color: 'var(--ink-tertiary)' }}>
                            Current Charges
                          </div>
                          <div className="tabular mt-1.5 text-[20px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                            {formatINR(s.current_bill_total)}
                          </div>
                        </div>
                        <div className="surface-card rounded-2xl p-4">
                          <div className="text-[11.5px] font-medium" style={{ color: 'var(--ink-tertiary)' }}>
                            Arrears / Credit
                          </div>
                          <div
                            className="tabular mt-1.5 text-[20px] font-semibold"
                            style={{ color: (s.total_arrears ?? 0) < 0 ? 'var(--green)' : 'var(--ink-primary)' }}
                          >
                            {formatINR(s.total_arrears)}
                          </div>
                        </div>
                        <div className="surface-card rounded-2xl p-4">
                          <div className="text-[11.5px] font-medium" style={{ color: 'var(--ink-tertiary)' }}>
                            Net Payable
                          </div>
                          <div className="tabular mt-1.5 text-[20px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                            {formatINR(s.net_bill_amount)}
                          </div>
                        </div>
                        <div className="surface-card rounded-2xl p-4">
                          <div className="text-[11.5px] font-medium" style={{ color: 'var(--ink-tertiary)' }}>
                            Due Date
                          </div>
                          <div className="tabular mt-1.5 text-[18px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                            {formatDate(s.due_date)}
                          </div>
                        </div>
                      </div>

                      {/* Friendly notice for credit-clamped / warnings */}
                      {s.is_credit_balance && (
                        <div
                          className="flex items-start gap-3 rounded-2xl border p-4"
                          style={{
                            background: 'var(--green-soft)',
                            borderColor: 'rgba(52, 199, 89, 0.25)',
                          }}
                        >
                          <Leaf className="mt-0.5 h-5 w-5 shrink-0" style={{ color: 'var(--green)' }} />
                          <div className="text-[13px] leading-relaxed">
                            <div className="font-semibold" style={{ color: 'var(--green)' }}>
                              Account is in credit — nothing due this cycle
                            </div>
                            <p className="mt-0.5" style={{ color: 'var(--ink-secondary)' }}>
                              After deducting {formatINR(s.current_bill_total)} in current charges, you carry a forward credit of{' '}
                              <span className="tabular font-semibold" style={{ color: 'var(--ink-primary)' }}>
                                {formatINR(s.credit_balance_rs)}
                              </span>
                              . That&apos;s why MSEDCL leaves the payable slip blank and shows ₹0 due.
                            </p>
                          </div>
                        </div>
                      )}

                      {s.review_warning_count > 0 && (
                        <div
                          className="space-y-1.5 rounded-2xl border p-4 text-[13px]"
                          style={{
                            background: 'var(--amber-soft)',
                            borderColor: 'rgba(255, 159, 10, 0.28)',
                            color: 'var(--amber)',
                          }}
                        >
                          <div className="flex items-center gap-1.5 font-semibold">
                            <AlertTriangle className="h-4 w-4" />
                            Items to double-check
                          </div>
                          {s.warnings
                            .filter((w) => w.severity === 'warning')
                            .map((w, i) => (
                              <div key={i} className="text-[12.5px]">
                                {w.message}
                              </div>
                            ))}
                        </div>
                      )}

                      {/* Meter Readings */}
                      {meterChannels.length > 0 && (
                        <div>
                          <h3 className="mb-3 flex items-center gap-1.5 text-[14px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                            <Gauge className="h-4 w-4" style={{ color: 'var(--accent)' }} />
                            Meter Readings
                          </h3>
                          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                            {meterChannels.map(([channel, vals]) => {
                              const accent =
                                channel === 'generation'
                                  ? 'var(--solar)'
                                  : channel === 'export'
                                  ? 'var(--green)'
                                  : 'var(--accent)'
                              return (
                                <div key={channel} className="surface-card rounded-2xl p-4">
                                  <div className="flex items-center justify-between">
                                    <span className="text-[12px] font-semibold uppercase tracking-wide" style={{ color: accent }}>
                                      {channel}
                                    </span>
                                    <span className="text-[11px]" style={{ color: 'var(--ink-tertiary)' }}>
                                      MF {vals.mf ?? 1}
                                    </span>
                                  </div>
                                  <div className="tabular mt-2 text-[24px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                                    {formatUnits(vals.consumption)}
                                  </div>
                                  <div className="tabular mt-2 flex items-center justify-between border-t pt-2 text-[11.5px]" style={{ borderColor: 'var(--hairline)', color: 'var(--ink-secondary)' }}>
                                    <span>Prev: {formatNumber(vals.previous_reading)}</span>
                                    <span>→</span>
                                    <span>Cur: {formatNumber(vals.current_reading)}</span>
                                  </div>
                                </div>
                              )
                            })}
                          </div>
                        </div>
                      )}

                      {/* Solar Banking snapshot */}
                      {(s.bank_solar_units != null || s.prev_bank_units != null) && (
                        <div className="surface-card flex flex-wrap items-center justify-between gap-4 rounded-2xl p-4">
                          <div className="flex items-center gap-3">
                            <div
                              className="flex h-10 w-10 items-center justify-center rounded-xl"
                              style={{ background: 'var(--solar-soft)', color: 'var(--solar)' }}
                            >
                              <Sun className="h-5 w-5" />
                            </div>
                            <div>
                              <div className="text-[13.5px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                                Solar Banking Units
                              </div>
                              <div className="text-[12px]" style={{ color: 'var(--ink-secondary)' }}>
                                Carried forward to future months
                              </div>
                            </div>
                          </div>
                          <div className="flex items-center gap-5">
                            <div>
                              <div className="text-[11px]" style={{ color: 'var(--ink-tertiary)' }}>Previous</div>
                              <div className="tabular text-[15px] font-semibold" style={{ color: 'var(--ink-secondary)' }}>
                                {formatUnits(s.prev_bank_units)}
                              </div>
                            </div>
                            <div>
                              <div className="text-[11px]" style={{ color: 'var(--ink-tertiary)' }}>Current</div>
                              <div className="tabular text-[15px] font-semibold" style={{ color: 'var(--solar)' }}>
                                {formatUnits(s.bank_solar_units)}
                              </div>
                            </div>
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {tab === 'details' && (
                    <div className="space-y-5">
                      {detail.sections.map((sec) => (
                        <div key={sec.title}>
                          <h3 className="mb-2 px-1 text-[12px] font-semibold uppercase tracking-wide" style={{ color: 'var(--ink-tertiary)' }}>
                            {sec.title}
                          </h3>
                          <div className="surface-card divide-y overflow-hidden rounded-2xl" style={{ borderColor: 'var(--hairline)' }}>
                            {sec.rows.map((row) => {
                              const text = renderFieldValue(row.value)
                              return (
                                <div
                                  key={row.key}
                                  className="group flex items-center justify-between gap-4 px-4 py-2.5 text-[13px]"
                                  style={{ borderColor: 'var(--hairline)' }}
                                >
                                  <span style={{ color: 'var(--ink-secondary)' }}>{row.label}</span>
                                  <div className="flex items-center gap-1.5 text-right">
                                    <span
                                      className="tabular font-medium"
                                      style={{ color: text === '—' ? 'var(--ink-tertiary)' : 'var(--ink-primary)' }}
                                    >
                                      {text}
                                    </span>
                                    <CopyButton value={text} />
                                  </div>
                                </div>
                              )
                            })}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {tab === 'tables' && (
                    <div className="space-y-6">
                      {detail.tables.map((t) => (
                        <div key={t.key}>
                          <h3 className="mb-2 flex items-center gap-1.5 px-1 text-[12px] font-semibold uppercase tracking-wide" style={{ color: 'var(--ink-tertiary)' }}>
                            <Table2 className="h-3.5 w-3.5" />
                            {t.title}
                          </h3>
                          <div className="surface-card overflow-hidden rounded-2xl">
                            <div className="overflow-x-auto">
                              <table className="w-full border-collapse text-left text-[12.5px]">
                                <thead>
                                  <tr className="border-b" style={{ borderColor: 'var(--hairline)', background: 'var(--bg-subtle)' }}>
                                    {t.columns.map((c) => (
                                      <th key={c.key} className="px-3.5 py-2.5 font-semibold" style={{ color: 'var(--ink-secondary)' }}>
                                        {titleCase(c.label)}
                                      </th>
                                    ))}
                                  </tr>
                                </thead>
                                <tbody className="divide-y" style={{ borderColor: 'var(--hairline)' }}>
                                  {t.rows.length === 0 ? (
                                    <tr>
                                      <td colSpan={t.columns.length} className="px-4 py-5 text-center" style={{ color: 'var(--ink-tertiary)' }}>
                                        No rows extracted
                                      </td>
                                    </tr>
                                  ) : (
                                    t.rows.map((r, ri) => (
                                      <tr key={ri}>
                                        {t.columns.map((c) => (
                                          <td key={c.key} className="tabular px-3.5 py-2.5" style={{ color: 'var(--ink-primary)' }}>
                                            {r[c.key] === null || r[c.key] === undefined ? '—' : String(r[c.key])}
                                          </td>
                                        ))}
                                      </tr>
                                    ))
                                  )}
                                </tbody>
                              </table>
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {tab === 'pdf' && (
                    <PdfViewer billKey={billKey} pageCount={s?.page_count || 2} hasPdf={s?.has_pdf} />
                  )}

                  {tab === 'split' && (
                    <div className="grid grid-cols-1 gap-5 md:grid-cols-12">
                      <div className="md:col-span-7">
                        <PdfViewer billKey={billKey} pageCount={s?.page_count || 2} hasPdf={s?.has_pdf} compact />
                      </div>
                      <div className="max-h-[75vh] space-y-4 overflow-y-auto pr-1 md:col-span-5">
                        <div className="surface-card rounded-2xl p-4">
                          <div className="mb-2.5 text-[11.5px] font-semibold uppercase tracking-wide" style={{ color: 'var(--ink-tertiary)' }}>
                            Key Extracted Values
                          </div>
                          <div className="divide-y text-[12.5px]" style={{ borderColor: 'var(--hairline)' }}>
                            {[
                              ['Consumer No.', s.consumer_number],
                              ['Bill No.', s.bill_no],
                              ['Bill Date', formatDate(s.bill_date)],
                              ['Due Date', formatDate(s.due_date)],
                              ['Meter No.', s.meter_no],
                              ['Current Bill', formatINR(s.current_bill_total)],
                              ['Arrears / Credit', formatINR(s.total_arrears)],
                              ['Net Payable', formatINR(s.net_bill_amount)],
                            ].map(([label, val]) => (
                              <div key={label} className="flex items-center justify-between py-2" style={{ borderColor: 'var(--hairline)' }}>
                                <span style={{ color: 'var(--ink-secondary)' }}>{label}</span>
                                <span className="tabular font-semibold" style={{ color: 'var(--ink-primary)' }}>{val || '—'}</span>
                              </div>
                            ))}
                          </div>
                        </div>

                        {meterChannels.length > 0 && (
                          <div className="surface-card rounded-2xl p-4">
                            <div className="mb-2.5 text-[11.5px] font-semibold uppercase tracking-wide" style={{ color: 'var(--ink-tertiary)' }}>
                              Meter Readings
                            </div>
                            <div className="space-y-2">
                              {meterChannels.map(([ch, v]) => (
                                <div key={ch} className="surface-subtle flex items-center justify-between rounded-xl px-3 py-2 text-[12.5px]">
                                  <span className="font-semibold capitalize" style={{ color: 'var(--ink-primary)' }}>{ch}</span>
                                  <span className="tabular" style={{ color: 'var(--ink-secondary)' }}>
                                    {formatNumber(v.previous_reading)} → {formatNumber(v.current_reading)} ({formatUnits(v.consumption, '')})
                                  </span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </>
              ) : null}
            </div>
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
