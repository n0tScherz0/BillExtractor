import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertCircle,
  CheckCircle2,
  CopyCheck,
  Download,
  FileUp,
  Loader2,
  RefreshCw,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import { formatMonth } from '../lib/format'

const ACTION_META = {
  added: { label: 'Added', icon: CheckCircle2, color: 'var(--green)', bg: 'var(--green-soft)' },
  revised: { label: 'Revised', icon: RefreshCw, color: 'var(--accent)', bg: 'var(--accent-soft)' },
  skipped: { label: 'Duplicate', icon: CopyCheck, color: 'var(--ink-secondary)', bg: 'var(--bg-subtle)' },
  failed: { label: 'Failed', icon: AlertCircle, color: 'var(--danger)', bg: 'var(--danger-soft)' },
}

export function DragDropOverlay({ visible }) {
  return (
    <AnimatePresence>
      {visible && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.16 }}
          className="glass-strong fixed inset-0 z-50 flex items-center justify-center p-6"
        >
          <motion.div
            initial={{ scale: 0.94, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            exit={{ scale: 0.95, opacity: 0 }}
            transition={{ type: 'spring', stiffness: 400, damping: 30 }}
            className="flex w-full max-w-md flex-col items-center rounded-[32px] border-2 border-dashed p-12 text-center"
            style={{
              borderColor: 'var(--accent)',
              background: 'var(--bg-elevated)',
              boxShadow: 'var(--shadow-elevated)',
            }}
          >
            <div
              className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl"
              style={{ background: 'var(--accent-soft)', color: 'var(--accent)' }}
            >
              <FileUp className="h-8 w-8" strokeWidth={1.9} />
            </div>
            <h2 className="text-2xl font-semibold tracking-tight" style={{ color: 'var(--ink-primary)' }}>
              Drop your bills here
            </h2>
            <p className="mt-2 text-[14.5px]" style={{ color: 'var(--ink-secondary)' }}>
              Release MSEDCL Type 1 or Type 2 PDFs to extract them instantly and update your Excel workbook.
            </p>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}

export function ExtractionModal({ state, onClose, onInspectBill }) {
  const open = state.processing || Boolean(state.report) || Boolean(state.error)

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4 backdrop-blur-sm"
          onClick={() => !state.processing && onClose()}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.94, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.95, y: 8 }}
            transition={{ type: 'spring', stiffness: 420, damping: 32 }}
            onClick={(e) => e.stopPropagation()}
            className="w-full max-w-lg overflow-hidden rounded-[28px] border p-6"
            style={{
              background: 'var(--bg-elevated)',
              borderColor: 'var(--hairline-strong)',
              boxShadow: 'var(--shadow-elevated)',
            }}
          >
            {state.processing ? (
              <div className="flex flex-col items-center py-8 text-center">
                <div
                  className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl"
                  style={{ background: 'var(--accent-soft)', color: 'var(--accent)' }}
                >
                  <Loader2 className="h-7 w-7 animate-spin" />
                </div>
                <h3 className="text-lg font-semibold tracking-tight" style={{ color: 'var(--ink-primary)' }}>
                  Extracting {state.fileCount === 1 ? 'bill' : `${state.fileCount} bills`}…
                </h3>
                <p className="mt-1.5 text-[14px]" style={{ color: 'var(--ink-secondary)' }}>
                  Detecting bill template, reading meter tables, and rebuilding Excel.
                </p>
              </div>
            ) : state.error ? (
              <div>
                <div className="flex items-start justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <div
                      className="flex h-10 w-10 items-center justify-center rounded-xl"
                      style={{ background: 'var(--danger-soft)', color: 'var(--danger)' }}
                    >
                      <AlertCircle className="h-5 w-5" />
                    </div>
                    <div>
                      <h3 className="text-[16px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                        Couldn&apos;t process PDF
                      </h3>
                      <p className="text-[13px]" style={{ color: 'var(--ink-secondary)' }}>
                        {state.error}
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={onClose}
                    className="cursor-pointer rounded-full p-1.5"
                    style={{ color: 'var(--ink-tertiary)' }}
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
                <div className="mt-5 flex justify-end">
                  <button
                    type="button"
                    onClick={onClose}
                    className="cursor-pointer rounded-full px-4 py-2 text-[13.5px] font-medium text-white"
                    style={{ background: 'var(--accent)' }}
                  >
                    Done
                  </button>
                </div>
              </div>
            ) : (
              <div>
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <h3 className="text-[19px] font-semibold tracking-tight" style={{ color: 'var(--ink-primary)' }}>
                      Extraction complete
                    </h3>
                    <p className="mt-0.5 text-[13.5px]" style={{ color: 'var(--ink-secondary)' }}>
                      {state.report.counts.added} added · {state.report.counts.revised} revised ·{' '}
                      {state.report.counts.skipped} duplicate{state.report.counts.skipped === 1 ? '' : 's'}
                      {state.report.counts.failed > 0 ? ` · ${state.report.counts.failed} failed` : ''}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={onClose}
                    className="cursor-pointer rounded-full p-1.5 transition-colors hover:opacity-80"
                    style={{ color: 'var(--ink-tertiary)', background: 'var(--bg-subtle)' }}
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                <div
                  className="mt-4 max-h-64 divide-y overflow-y-auto rounded-2xl border"
                  style={{ borderColor: 'var(--hairline)', background: 'var(--bg-subtle)' }}
                >
                  {state.report.results.map((item, idx) => {
                    const meta = ACTION_META[item.action] || ACTION_META.skipped
                    const Icon = meta.icon
                    return (
                      <div
                        key={`${item.source_file}-${idx}`}
                        className="flex items-center justify-between gap-3 px-4 py-3"
                        style={{ borderColor: 'var(--hairline)' }}
                      >
                        <div className="min-w-0">
                          <div className="truncate text-[13.5px] font-medium" style={{ color: 'var(--ink-primary)' }}>
                            {item.source_file}
                          </div>
                          <div className="truncate text-[12px]" style={{ color: 'var(--ink-secondary)' }}>
                            {item.error
                              ? item.error
                              : item.summary
                              ? `${item.summary.consumer_name} · ${formatMonth(item.summary.bill_month)}`
                              : 'Processed'}
                          </div>
                        </div>
                        <div className="flex shrink-0 items-center gap-2">
                          {item.key && (
                            <button
                              type="button"
                              onClick={() => {
                                onClose()
                                onInspectBill(item.key)
                              }}
                              className="cursor-pointer text-[12px] font-medium"
                              style={{ color: 'var(--accent)' }}
                            >
                              Inspect
                            </button>
                          )}
                          <span
                            className="inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11.5px] font-semibold"
                            style={{ color: meta.color, background: meta.bg }}
                          >
                            <Icon className="h-3.5 w-3.5" />
                            {meta.label}
                          </span>
                        </div>
                      </div>
                    )
                  })}
                </div>

                {state.report.export_warning ? (
                  <div
                    className="mt-3 rounded-xl px-3 py-2 text-[12px]"
                    style={{ background: 'var(--amber-soft)', color: 'var(--amber)' }}
                  >
                    Bills were saved, but Excel could not be updated: {state.report.export_warning}
                  </div>
                ) : state.report.export_dir ? (
                  <div className="mt-3 truncate text-[12px]" style={{ color: 'var(--ink-tertiary)' }} title={state.report.export_dir}>
                    Excel updated in: <span className="font-mono">{state.report.export_dir}</span>
                  </div>
                ) : null}

                <div className="mt-5 flex flex-wrap items-center justify-between gap-2">
                  <a
                    href={api.excelDownloadUrl()}
                    className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-[13.5px] font-medium transition-opacity hover:opacity-85"
                    style={{ background: 'var(--green-soft)', color: 'var(--green)' }}
                  >
                    <Download className="h-4 w-4" />
                    Download Excel
                  </a>
                  <button
                    type="button"
                    onClick={onClose}
                    className="cursor-pointer rounded-full px-5 py-2 text-[13.5px] font-medium text-white"
                    style={{ background: 'var(--accent)' }}
                  >
                    Done
                  </button>
                </div>
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  )
}
