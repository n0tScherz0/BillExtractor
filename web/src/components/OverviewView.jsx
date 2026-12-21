import { motion } from 'framer-motion'
import {
  AlertTriangle,
  CheckCircle2,
  ChevronRight,
  Download,
  FileSpreadsheet,
  FileUp,
  FolderSearch,
  Leaf,
  ReceiptText,
  Users,
} from 'lucide-react'
import { api } from '../lib/api'
import { formatDate, formatINR, formatMonth, formatTimestamp } from '../lib/format'

const fade = {
  hidden: { opacity: 0, y: 10 },
  show: (i = 0) => ({
    opacity: 1,
    y: 0,
    transition: { delay: i * 0.04, duration: 0.3, ease: [0.22, 1, 0.36, 1] },
  }),
}

export default function OverviewView({
  data,
  onAddClick,
  onImportFolder,
  onInspectBill,
  onNavigate,
  onOpenConsumerBills,
  importingFolder,
}) {
  const m = data?.metrics || {}
  const consumers = data?.consumers || []
  const recentBills = (data?.recent_bills || []).slice(0, 6)
  const folderPdfCount = data?.bills_folder_pdfs?.length || 0
  const hasBills = (m.total_bills || 0) > 0
  const excel = data?.excel || {}

  // Customers needing attention across the whole portfolio
  const attentionItems = consumers.filter(
    (c) =>
      c.continuity_warnings.length > 0 ||
      c.gaps.length > 0 ||
      c.bills.some((b) => b.review_warning_count > 0)
  )
  const attentionCount = attentionItems.length

  if (!hasBills) {
    return (
      <div className="mx-auto max-w-[780px] px-4 py-14 sm:px-6 sm:py-20">
        <motion.div initial="hidden" animate="show" variants={fade} className="text-center">
          <h1
            className="tracking-tight-display text-[36px] font-semibold sm:text-[48px]"
            style={{ color: 'var(--ink-primary)', lineHeight: 1.08 }}
          >
            Add your MSEDCL bills
          </h1>
          <p
            className="mx-auto mt-3 max-w-md text-[15.5px] leading-relaxed"
            style={{ color: 'var(--ink-secondary)' }}
          >
            Drop PDF bills for any number of customers. Everything stays local and updates your Excel workbook automatically.
          </p>

          <button
            type="button"
            onClick={onAddClick}
            className="surface-card surface-card-interactive mt-9 flex w-full cursor-pointer flex-col items-center rounded-[28px] border-2 border-dashed px-6 py-14 text-center"
            style={{ borderColor: 'var(--hairline-strong)' }}
          >
            <div
              className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl"
              style={{ background: 'var(--accent-soft)', color: 'var(--accent)' }}
            >
              <FileUp className="h-7 w-7" strokeWidth={1.9} />
            </div>
            <div className="text-[16.5px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
              Drop PDF bills here, or click to select
            </div>
            <div className="mt-1 text-[13.5px]" style={{ color: 'var(--ink-secondary)' }}>
              Type 1 (Marathi) &amp; Type 2 (English) are detected automatically
            </div>
            <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
              <span
                className="rounded-full px-5 py-2.5 text-[14px] font-medium text-white"
                style={{ background: 'var(--accent)' }}
              >
                Select PDFs
              </span>
              {folderPdfCount > 0 && (
                <span
                  role="button"
                  tabIndex={0}
                  onClick={(e) => {
                    e.stopPropagation()
                    onImportFolder()
                  }}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.stopPropagation()
                      onImportFolder()
                    }
                  }}
                  className="surface-subtle inline-flex items-center gap-1.5 rounded-full px-5 py-2.5 text-[14px] font-medium"
                  style={{ color: 'var(--ink-primary)' }}
                >
                  <FolderSearch className="h-4 w-4" />
                  {importingFolder ? 'Importing…' : `Import ${folderPdfCount} from Bills folder`}
                </span>
              )}
            </div>
          </button>
        </motion.div>
      </div>
    )
  }

  return (
    <div className="mx-auto max-w-[1180px] px-4 pb-16 pt-8 sm:px-6 sm:pt-10">
      {/* Clean top bar row */}
      <motion.section
        initial="hidden"
        animate="show"
        variants={fade}
        className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end"
      >
        <div>
          <h1
            className="tracking-tight-display text-[30px] font-semibold leading-tight sm:text-[36px]"
            style={{ color: 'var(--ink-primary)' }}
          >
            Workspace
          </h1>
          <p className="mt-1 text-[14px]" style={{ color: 'var(--ink-secondary)' }}>
            Drop PDFs anytime to extract bills, check continuity across customers, and update Excel.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {folderPdfCount > 0 && (
            <button
              type="button"
              onClick={onImportFolder}
              disabled={importingFolder}
              className="surface-card inline-flex cursor-pointer items-center gap-1.5 rounded-full px-4 py-2 text-[13px] font-medium"
              style={{ color: 'var(--ink-primary)' }}
            >
              <FolderSearch className="h-4 w-4" style={{ color: 'var(--accent)' }} />
              {importingFolder ? 'Scanning…' : `Scan Bills folder (${folderPdfCount})`}
            </button>
          )}
          <a
            href={api.excelDownloadUrl()}
            className="inline-flex items-center gap-1.5 rounded-full px-4 py-2 text-[13px] font-medium transition-opacity hover:opacity-90"
            style={{ background: 'var(--ink-primary)', color: 'var(--bg-elevated)' }}
          >
            <Download className="h-4 w-4" />
            Download Excel
          </a>
        </div>
      </motion.section>

      {/* Primary Dropzone — front & center for daily workflow */}
      <motion.button
        type="button"
        custom={1}
        initial="hidden"
        animate="show"
        variants={fade}
        onClick={onAddClick}
        className="surface-card surface-card-interactive group mt-7 flex w-full cursor-pointer flex-col items-center justify-between gap-4 rounded-[26px] border-2 border-dashed px-6 py-7 text-left sm:flex-row sm:px-8"
        style={{ borderColor: 'var(--hairline-strong)' }}
      >
        <div className="flex flex-col items-center gap-4 text-center sm:flex-row sm:text-left">
          <div
            className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl transition-transform duration-200 group-hover:scale-105"
            style={{ background: 'var(--accent-soft)', color: 'var(--accent)' }}
          >
            <FileUp className="h-6 w-6" strokeWidth={2} />
          </div>
          <div>
            <div className="text-[16px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
              Drop PDF bills anywhere to extract
            </div>
            <div className="mt-0.5 text-[13px]" style={{ color: 'var(--ink-secondary)' }}>
              Upload one or many bills at once. Duplicates are skipped and revisions are tracked automatically.
            </div>
          </div>
        </div>
        <span
          className="shrink-0 rounded-full px-4 py-2 text-[13px] font-medium text-white"
          style={{ background: 'var(--accent)' }}
        >
          Choose Files
        </span>
      </motion.button>

      {/* Essential 4-metric strip (built for multi-customer scale) */}
      <motion.section
        custom={2}
        initial="hidden"
        animate="show"
        variants={fade}
        className="mt-5 grid grid-cols-2 gap-3.5 lg:grid-cols-4"
      >
        <button
          type="button"
          onClick={() => onNavigate('bills')}
          className="surface-card surface-card-interactive cursor-pointer rounded-[22px] p-5 text-left"
        >
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium" style={{ color: 'var(--ink-secondary)' }}>
              Bills
            </span>
            <ReceiptText className="h-4 w-4" style={{ color: 'var(--ink-tertiary)' }} />
          </div>
          <div className="tabular tracking-tight-display mt-2 text-[30px] font-semibold leading-none" style={{ color: 'var(--ink-primary)' }}>
            {m.total_bills}
          </div>
          <div className="tabular mt-2 text-[12px]" style={{ color: 'var(--ink-tertiary)' }}>
            Type 1: {m.type1_count} · Type 2: {m.type2_count}
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('consumers')}
          className="surface-card surface-card-interactive cursor-pointer rounded-[22px] p-5 text-left"
        >
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium" style={{ color: 'var(--ink-secondary)' }}>
              Customers
            </span>
            <Users className="h-4 w-4" style={{ color: 'var(--ink-tertiary)' }} />
          </div>
          <div className="tabular tracking-tight-display mt-2 text-[30px] font-semibold leading-none" style={{ color: 'var(--ink-primary)' }}>
            {m.total_consumers}
          </div>
          <div className="mt-2 text-[12px]" style={{ color: 'var(--ink-tertiary)' }}>
            View accounts &amp; timelines
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('consumers')}
          className="surface-card surface-card-interactive cursor-pointer rounded-[22px] p-5 text-left"
        >
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium" style={{ color: 'var(--ink-secondary)' }}>
              Needs Attention
            </span>
            {attentionCount === 0 ? (
              <CheckCircle2 className="h-4 w-4" style={{ color: 'var(--green)' }} />
            ) : (
              <AlertTriangle className="h-4 w-4" style={{ color: 'var(--amber)' }} />
            )}
          </div>
          <div
            className="tabular tracking-tight-display mt-2 text-[30px] font-semibold leading-none"
            style={{ color: attentionCount === 0 ? 'var(--green)' : 'var(--amber)' }}
          >
            {attentionCount}
          </div>
          <div className="mt-2 text-[12px]" style={{ color: 'var(--ink-tertiary)' }}>
            {attentionCount === 0
              ? 'All customers look clean'
              : `${attentionCount} ${attentionCount === 1 ? 'customer' : 'customers'} flagged`}
          </div>
        </button>

        <button
          type="button"
          onClick={() => onNavigate('export')}
          className="surface-card surface-card-interactive cursor-pointer rounded-[22px] p-5 text-left"
        >
          <div className="flex items-center justify-between">
            <span className="text-[12.5px] font-medium" style={{ color: 'var(--ink-secondary)' }}>
              Excel Workbook
            </span>
            <FileSpreadsheet className="h-4 w-4" style={{ color: 'var(--green)' }} />
          </div>
          <div className="tracking-tight-head mt-2 truncate text-[17px] font-semibold leading-snug" style={{ color: 'var(--ink-primary)' }}>
            {excel.exists ? `${excel.sheets?.length || 0} sheets ready` : 'Not built'}
          </div>
          <div className="mt-2 truncate text-[12px]" style={{ color: 'var(--ink-tertiary)' }}>
            {excel.updated_at ? `Updated ${formatTimestamp(excel.updated_at)}` : 'Updates on upload'}
          </div>
        </button>
      </motion.section>

      {/* Attention Queue — only visible when something actually needs review */}
      {attentionItems.length > 0 && (
        <motion.section
          custom={3}
          initial="hidden"
          animate="show"
          variants={fade}
          className="mt-7"
        >
          <div className="mb-2.5 px-1 text-[14px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
            Needs Attention
          </div>
          <div className="surface-card divide-y overflow-hidden rounded-[22px]" style={{ borderColor: 'var(--hairline)' }}>
            {attentionItems.slice(0, 6).map((c) => {
              const issues = [
                c.gaps.length > 0 && `${c.gaps.length} missing month${c.gaps.length > 1 ? 's' : ''}`,
                c.continuity_warnings.length > 0 && `${c.continuity_warnings.length} reading gap${c.continuity_warnings.length > 1 ? 's' : ''}`,
                c.bills.some((b) => b.review_warning_count > 0) && 'bill needs review',
              ]
                .filter(Boolean)
                .join(' · ')
              return (
                <button
                  key={c.consumer_number}
                  type="button"
                  onClick={() => onOpenConsumerBills(c.consumer_number)}
                  className="group flex w-full cursor-pointer items-center justify-between gap-4 px-5 py-3.5 text-left transition-colors hover:bg-black/[0.025] dark:hover:bg-white/[0.035]"
                  style={{ borderColor: 'var(--hairline)' }}
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span
                      className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full"
                      style={{ background: 'var(--amber-soft)', color: 'var(--amber)' }}
                    >
                      <AlertTriangle className="h-4 w-4" />
                    </span>
                    <div className="min-w-0">
                      <div className="truncate text-[14px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                        {c.consumer_name}
                      </div>
                      <div className="truncate text-[12px]" style={{ color: 'var(--amber)' }}>
                        #{c.consumer_number} · {issues}
                      </div>
                    </div>
                  </div>
                  <ChevronRight className="h-4 w-4 shrink-0" style={{ color: 'var(--ink-tertiary)' }} />
                </button>
              )
            })}
          </div>
        </motion.section>
      )}

      {/* Recent Bills */}
      <motion.section
        custom={4}
        initial="hidden"
        animate="show"
        variants={fade}
        className="mt-7"
      >
        <div className="mb-2.5 flex items-center justify-between px-1">
          <h2 className="text-[15px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
            Recent Bills
          </h2>
          <button
            type="button"
            onClick={() => onNavigate('bills')}
            className="inline-flex cursor-pointer items-center gap-0.5 text-[13px] font-medium"
            style={{ color: 'var(--accent)' }}
          >
            See all
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>

        <div className="surface-card divide-y overflow-hidden rounded-[22px]" style={{ borderColor: 'var(--hairline)' }}>
          {recentBills.map((bill) => (
            <button
              key={bill.key}
              type="button"
              onClick={() => onInspectBill(bill.key)}
              className="group flex w-full cursor-pointer items-center justify-between gap-4 px-5 py-3 text-left transition-colors hover:bg-black/[0.025] dark:hover:bg-white/[0.035]"
              style={{ borderColor: 'var(--hairline)' }}
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="truncate text-[14px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                    {bill.consumer_name}
                  </span>
                  <span
                    className="rounded-full px-2 py-0.5 text-[10.5px] font-medium"
                    style={{ background: 'var(--bg-subtle)', color: 'var(--ink-secondary)' }}
                  >
                    {bill.bill_type === 'type1' ? 'Type 1' : 'Type 2'}
                  </span>
                  {bill.is_credit_balance && (
                    <span
                      className="inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[10.5px] font-semibold"
                      style={{ background: 'var(--green-soft)', color: 'var(--green)' }}
                    >
                      <Leaf className="h-2.5 w-2.5" />
                      Credit
                    </span>
                  )}
                </div>
                <div className="tabular mt-0.5 truncate text-[12px]" style={{ color: 'var(--ink-secondary)' }}>
                  {formatMonth(bill.bill_month, true)} · #{bill.consumer_number} · {formatDate(bill.bill_date)}
                </div>
              </div>

              <div className="flex shrink-0 items-center gap-3">
                <div className="text-right">
                  <div className="tabular text-[14px] font-semibold" style={{ color: 'var(--ink-primary)' }}>
                    {formatINR(bill.net_bill_amount)}
                  </div>
                  <div className="tabular text-[11px]" style={{ color: 'var(--ink-tertiary)' }}>
                    charges {formatINR(bill.current_bill_total, { compact: true })}
                  </div>
                </div>
                <ChevronRight
                  className="h-4 w-4 transition-transform group-hover:translate-x-0.5"
                  style={{ color: 'var(--ink-tertiary)' }}
                />
              </div>
            </button>
          ))}
        </div>
      </motion.section>
    </div>
  )
}
