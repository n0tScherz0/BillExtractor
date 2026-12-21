import { useState } from 'react'
import { motion } from 'framer-motion'
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  CopyCheck,
  Download,
  ExternalLink,
  FileSpreadsheet,
  FolderCog,
  FolderOpen,
  HardDrive,
  History,
  Pencil,
  RefreshCw,
  RotateCcw,
  Trash2,
  X,
} from 'lucide-react'
import { api } from '../lib/api'
import { formatBytes, formatTimestamp } from '../lib/format'

const AUDIT_COLORS = {
  added: { label: 'Added', color: 'var(--green)', bg: 'var(--green-soft)', icon: CheckCircle2 },
  revised: { label: 'Revised', color: 'var(--accent)', bg: 'var(--accent-soft)', icon: RefreshCw },
  skipped: { label: 'Duplicate', color: 'var(--ink-secondary)', bg: 'var(--bg-subtle)', icon: CopyCheck },
  deleted: { label: 'Removed', color: 'var(--danger)', bg: 'var(--danger-soft)', icon: Trash2 },
  failed: { label: 'Failed', color: 'var(--danger)', bg: 'var(--danger-soft)', icon: AlertTriangle },
  reset: { label: 'Reset', color: 'var(--amber)', bg: 'var(--amber-soft)', icon: RotateCcw },
}

function FolderControl({
  label,
  hint,
  path,
  isCustom,
  notWritable = false,
  placeholder,
  onPick,
  onSave,
  onReset,
  onOpen,
  onToast,
}) {
  const [picking, setPicking] = useState(false)
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState('')
  const [saving, setSaving] = useState(false)

  const handlePick = async () => {
    setPicking(true)
    try {
      const res = await onPick()
      if (!res.picker_available) {
        setDraft(path)
        setEditing(true)
        onToast('Enter a folder path below (picker unavailable in headless mode)', 'error')
      }
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setPicking(false)
    }
  }

  const handleSave = async (e) => {
    e?.preventDefault()
    if (!draft.trim()) return
    setSaving(true)
    try {
      await onSave(draft.trim())
      setEditing(false)
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  const handleReset = async () => {
    setSaving(true)
    try {
      await onReset()
      setEditing(false)
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div>
      <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-[12px] font-semibold uppercase tracking-wide" style={{ color: 'var(--ink-tertiary)' }}>
            {label}
          </span>
          <span
            className="rounded-full px-2 py-0.5 text-[10.5px] font-semibold"
            style={{
              background: isCustom ? 'var(--accent-soft)' : 'var(--bg-subtle)',
              color: isCustom ? 'var(--accent)' : 'var(--ink-secondary)',
            }}
          >
            {isCustom ? 'Custom' : 'Default'}
          </span>
          {notWritable && (
            <span
              className="inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-semibold"
              style={{ background: 'var(--danger-soft)', color: 'var(--danger)' }}
            >
              <AlertTriangle className="h-3 w-3" />
              Not writable
            </span>
          )}
          {hint && (
            <span className="text-[11.5px]" style={{ color: 'var(--ink-tertiary)' }}>
              {hint}
            </span>
          )}
        </div>

        {isCustom && !editing && (
          <button
            type="button"
            onClick={handleReset}
            disabled={saving}
            className="cursor-pointer text-[12px] font-medium"
            style={{ color: 'var(--ink-secondary)' }}
          >
            Reset to default
          </button>
        )}
      </div>

      {!editing ? (
        <div className="surface-subtle flex flex-col justify-between gap-3 rounded-2xl px-4 py-3 sm:flex-row sm:items-center">
          <div className="min-w-0 flex-1 font-mono text-[12.5px]" style={{ color: 'var(--ink-primary)' }}>
            <span className="block truncate" title={path}>
              {path || '—'}
            </span>
          </div>
          <div className="flex shrink-0 flex-wrap items-center gap-2">
            {onOpen && (
              <button
                type="button"
                onClick={onOpen}
                title="Open folder"
                className="surface-card inline-flex cursor-pointer items-center gap-1 rounded-full px-3 py-1.5 text-[12px] font-medium"
                style={{ color: 'var(--ink-secondary)' }}
              >
                <FolderOpen className="h-3.5 w-3.5" />
                Open
              </button>
            )}
            <button
              type="button"
              onClick={() => {
                setDraft(path)
                setEditing(true)
              }}
              title="Edit path manually"
              className="surface-card inline-flex cursor-pointer items-center gap-1 rounded-full px-3 py-1.5 text-[12px] font-medium"
              style={{ color: 'var(--ink-secondary)' }}
            >
              <Pencil className="h-3.5 w-3.5" />
              Edit
            </button>
            <button
              type="button"
              onClick={handlePick}
              disabled={picking}
              className="inline-flex cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-1.5 text-[12px] font-medium text-white disabled:opacity-60"
              style={{ background: 'var(--accent)' }}
            >
              <FolderCog className="h-3.5 w-3.5" />
              {picking ? 'Opening…' : 'Choose Folder…'}
            </button>
          </div>
        </div>
      ) : (
        <form
          onSubmit={handleSave}
          className="surface-subtle flex flex-col gap-2.5 rounded-2xl p-3 sm:flex-row sm:items-center"
        >
          <input
            type="text"
            autoFocus
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            placeholder={placeholder}
            className="surface-card flex-1 rounded-xl px-3.5 py-2 font-mono text-[12.5px] outline-none focus:ring-2 focus:ring-[var(--accent)]/35"
            style={{ color: 'var(--ink-primary)' }}
          />
          <div className="flex shrink-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="surface-card inline-flex cursor-pointer items-center gap-1 rounded-full px-3 py-1.5 text-[12px] font-medium"
              style={{ color: 'var(--ink-secondary)' }}
            >
              <X className="h-3.5 w-3.5" />
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving || !draft.trim()}
              className="inline-flex cursor-pointer items-center gap-1 rounded-full px-3.5 py-1.5 text-[12px] font-medium text-white disabled:opacity-50"
              style={{ background: 'var(--accent)' }}
            >
              <Check className="h-3.5 w-3.5" />
              {saving ? 'Saving…' : 'Save'}
            </button>
          </div>
        </form>
      )}
    </div>
  )
}

export default function ExportView({ data, onRefresh, onToast }) {
  const [rebuilding, setRebuilding] = useState(false)
  const [resetStep, setResetStep] = useState(0)
  const [resetting, setResetting] = useState(false)

  const excel = data?.excel || {}
  const settings = data?.settings || {}
  const paths = data?.paths || {}
  const audit = data?.audit || []
  const hasBills = (data?.metrics?.total_bills || 0) > 0
  const exportDir = settings.export_dir || paths.output_dir || ''
  const billsDir = settings.bills_dir || paths.bills_dir || ''
  const billsCount = settings.bills_pdf_count ?? data?.bills_folder_pdfs?.length ?? 0

  const handleRebuild = async () => {
    setRebuilding(true)
    try {
      const res = await api.rebuildExcel()
      onToast(`Workbook saved to ${res.export_dir}`)
      await onRefresh()
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setRebuilding(false)
    }
  }

  const handleOpen = async (target) => {
    try {
      const res = await api.openTarget(target)
      onToast(res.opened ? `Opened ${target}` : `Saved at ${res.path}`)
    } catch (err) {
      onToast(err.message, 'error')
    }
  }

  const handleReset = async () => {
    setResetting(true)
    try {
      await api.resetStore()
      setResetStep(0)
      onToast('Store cleared (backup saved in data/)')
      await onRefresh()
    } catch (err) {
      onToast(err.message, 'error')
    } finally {
      setResetting(false)
    }
  }

  return (
    <div className="mx-auto max-w-[1180px] px-4 pb-16 pt-8 sm:px-6 sm:pt-10">
      <div>
        <h1
          className="tracking-tight-display text-[30px] font-semibold leading-tight sm:text-[36px]"
          style={{ color: 'var(--ink-primary)' }}
        >
          Export &amp; Folders
        </h1>
        <p className="mt-1 text-[14px]" style={{ color: 'var(--ink-secondary)' }}>
          Manage your Excel export folder, source Bills folder, and recent activity.
        </p>
      </div>

      {/* Excel & Folders Card */}
      <motion.section
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.28 }}
        className="surface-card mt-6 overflow-hidden rounded-[26px] p-6"
      >
        <div className="flex flex-col justify-between gap-5 lg:flex-row lg:items-center">
          <div className="flex items-start gap-4">
            <div
              className="flex h-13 w-13 shrink-0 items-center justify-center rounded-2xl text-white"
              style={{
                background: 'linear-gradient(145deg, #27ae60 0%, #16803d 100%)',
                boxShadow: '0 6px 18px rgba(39, 174, 96, 0.25)',
              }}
            >
              <FileSpreadsheet className="h-6.5 w-6.5" />
            </div>
            <div>
              <div className="text-[11px] font-semibold uppercase tracking-wide" style={{ color: 'var(--green)' }}>
                {excel.exists ? 'Workbook Ready' : 'Not Generated Yet'}
              </div>
              <h2 className="tracking-tight-head mt-0.5 text-[20px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                {excel.filename || 'bills_latest.xlsx'}
              </h2>
              <div className="tabular mt-0.5 text-[12.5px]" style={{ color: 'var(--ink-secondary)' }}>
                {excel.exists
                  ? `${formatBytes(excel.size_bytes)} · Updated ${formatTimestamp(excel.updated_at)}`
                  : 'Upload PDF bills to build your first Excel report.'}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {excel.exists && (
              <a
                href={api.excelDownloadUrl()}
                className="inline-flex items-center gap-1.5 rounded-full px-4.5 py-2 text-[13px] font-medium text-white transition-opacity hover:opacity-90"
                style={{ background: 'var(--green)' }}
              >
                <Download className="h-4 w-4" />
                Download .xlsx
              </a>
            )}
            <button
              type="button"
              onClick={() => handleOpen('excel')}
              disabled={!excel.exists}
              className="surface-subtle inline-flex cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-2 text-[13px] font-medium disabled:cursor-not-allowed disabled:opacity-40"
              style={{ color: 'var(--ink-primary)' }}
            >
              <ExternalLink className="h-4 w-4" />
              Open in Excel
            </button>
            <button
              type="button"
              onClick={handleRebuild}
              disabled={rebuilding || !hasBills}
              className="surface-subtle inline-flex cursor-pointer items-center gap-1.5 rounded-full px-3.5 py-2 text-[13px] font-medium disabled:cursor-not-allowed disabled:opacity-40"
              style={{ color: 'var(--ink-primary)' }}
            >
              <RefreshCw className={`h-4 w-4 ${rebuilding ? 'animate-spin' : ''}`} />
              {rebuilding ? 'Rebuilding…' : 'Rebuild'}
            </button>
          </div>
        </div>

        {/* Selectable folders */}
        <div className="mt-6 space-y-4 border-t pt-5" style={{ borderColor: 'var(--hairline)' }}>
          <FolderControl
            label="Excel Export Folder"
            path={exportDir}
            isCustom={settings.is_custom}
            notWritable={settings.exists && !settings.writable}
            placeholder="Full folder path (e.g. C:\Users\Name\Documents\MSEDCL Reports)"
            onOpen={() => handleOpen('folder')}
            onToast={onToast}
            onPick={async () => {
              const res = await api.pickExportDir()
              if (res.selected) {
                onToast(res.rebuilt ? 'Export folder updated and Excel rebuilt' : 'Export folder updated')
                await onRefresh()
              }
              return res
            }}
            onSave={async (val) => {
              const res = await api.setExportDir(val, true)
              onToast(res.rebuilt ? 'Export folder updated and Excel rebuilt' : 'Export folder updated')
              await onRefresh()
            }}
            onReset={async () => {
              await api.resetExportDir()
              onToast('Export folder reset to default')
              await onRefresh()
            }}
          />

          <FolderControl
            label="Bills Folder"
            hint={billsCount > 0 ? `${billsCount} PDF${billsCount === 1 ? '' : 's'} found` : 'No PDFs yet'}
            path={billsDir}
            isCustom={settings.bills_is_custom}
            placeholder="Full folder path (e.g. C:\Users\Name\Documents\Electricity Bills)"
            onOpen={() => handleOpen('bills')}
            onToast={onToast}
            onPick={async () => {
              const res = await api.pickBillsDir()
              if (res.selected) {
                onToast('Bills folder updated')
                await onRefresh()
              }
              return res
            }}
            onSave={async (val) => {
              await api.setBillsDir(val)
              onToast('Bills folder updated')
              await onRefresh()
            }}
            onReset={async () => {
              await api.resetBillsDir()
              onToast('Bills folder reset to default')
              await onRefresh()
            }}
          />
        </div>
      </motion.section>

      {/* Bottom 2-column grid */}
      <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Activity Log */}
        <section className="surface-card rounded-[24px] p-6 lg:col-span-7">
          <div className="mb-4 flex items-center gap-2">
            <History className="h-4.5 w-4.5" style={{ color: 'var(--accent)' }} />
            <h2 className="tracking-tight-head text-[16px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
              Recent Activity
            </h2>
          </div>

          {audit.length === 0 ? (
            <div className="surface-subtle rounded-2xl p-8 text-center text-[13px]" style={{ color: 'var(--ink-secondary)' }}>
              Uploads, revisions, and deletions made in Bill Studio will appear here.
            </div>
          ) : (
            <div className="divide-y" style={{ borderColor: 'var(--hairline)' }}>
              {audit.map((entry, idx) => {
                const meta = AUDIT_COLORS[entry.action] || AUDIT_COLORS.skipped
                const Icon = meta.icon
                return (
                  <div
                    key={`${entry.timestamp}-${idx}`}
                    className="flex items-center justify-between gap-3 py-2.5"
                    style={{ borderColor: 'var(--hairline)' }}
                  >
                    <div className="min-w-0">
                      <div className="truncate text-[13px] font-medium" style={{ color: 'var(--ink-primary)' }}>
                        {entry.source_file}
                      </div>
                      <div className="tabular text-[11.5px]" style={{ color: 'var(--ink-tertiary)' }}>
                        {formatTimestamp(entry.timestamp)}
                        {entry.consumer_number ? ` · ${entry.consumer_number}` : ''}
                      </div>
                    </div>
                    <span
                      className="inline-flex shrink-0 items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold"
                      style={{ color: meta.color, background: meta.bg }}
                    >
                      <Icon className="h-3 w-3" />
                      {meta.label}
                    </span>
                  </div>
                )
              })}
            </div>
          )}
        </section>

        {/* Data Safety */}
        <section className="surface-card flex flex-col justify-between rounded-[24px] p-6 lg:col-span-5">
          <div>
            <div className="mb-4 flex items-center gap-2">
              <HardDrive className="h-4.5 w-4.5" style={{ color: 'var(--ink-secondary)' }} />
              <h2 className="tracking-tight-head text-[16px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                Local Database
              </h2>
            </div>

            <div className="surface-subtle rounded-2xl px-3.5 py-3">
              <div className="text-[11px] font-medium" style={{ color: 'var(--ink-tertiary)' }}>
                Stored Data File
              </div>
              <div className="mt-0.5 truncate font-mono text-[11.5px]" style={{ color: 'var(--ink-primary)' }} title={paths.store_path || ''}>
                {paths.store_path || '—'}
              </div>
            </div>
            <p className="mt-3 text-[12.5px] leading-relaxed" style={{ color: 'var(--ink-secondary)' }}>
              All extracted bills stay strictly on this computer. Resetting creates a timestamped backup inside <code>data/</code> first.
            </p>
          </div>

          <div className="mt-6 border-t pt-4" style={{ borderColor: 'var(--hairline)' }}>
            {resetStep === 0 ? (
              <button
                type="button"
                onClick={() => setResetStep(1)}
                className="inline-flex cursor-pointer items-center gap-1.5 rounded-full px-4 py-2 text-[12.5px] font-medium transition-opacity hover:opacity-80"
                style={{ background: 'var(--danger-soft)', color: 'var(--danger)' }}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Reset All Stored Data…
              </button>
            ) : (
              <div className="space-y-2.5 rounded-2xl p-3.5" style={{ background: 'var(--danger-soft)' }}>
                <div className="text-[12.5px] font-medium" style={{ color: 'var(--danger)' }}>
                  Are you sure? A backup JSON file will be saved inside <code>data/</code> first.
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setResetStep(0)}
                    className="cursor-pointer rounded-full px-3 py-1.5 text-[12px] font-medium"
                    style={{ background: 'var(--bg-elevated)', color: 'var(--ink-primary)' }}
                  >
                    Cancel
                  </button>
                  <button
                    type="button"
                    disabled={resetting}
                    onClick={handleReset}
                    className="cursor-pointer rounded-full px-3.5 py-1.5 text-[12px] font-semibold text-white"
                    style={{ background: 'var(--danger)' }}
                  >
                    {resetting ? 'Resetting…' : 'Confirm Reset'}
                  </button>
                </div>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}
