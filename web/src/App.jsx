import { useCallback, useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertCircle, CheckCircle2, Loader2 } from 'lucide-react'
import Header from './components/Header'
import OverviewView from './components/OverviewView'
import BillsView from './components/BillsView'
import ConsumersView from './components/ConsumersView'
import ExportView from './components/ExportView'
import BillInspector from './components/BillInspector'
import { DragDropOverlay, ExtractionModal } from './components/UploadOverlay'
import { api } from './lib/api'

function resolveIsDark(theme) {
  if (theme === 'dark') return true
  if (theme === 'light') return false
  return window.matchMedia('(prefers-color-scheme: dark)').matches
}

export default function App() {
  const [theme, setTheme] = useState(() => localStorage.getItem('bill-studio-theme') || 'system')

  const [activeTab, setActiveTab] = useState('overview')
  const [consumerFilter, setConsumerFilter] = useState('')
  const [selectedBillKey, setSelectedBillKey] = useState(null)

  const [overview, setOverview] = useState(null)
  const [bills, setBills] = useState([])
  const [loading, setLoading] = useState(true)
  const [apiError, setApiError] = useState(null)

  const [dragging, setDragging] = useState(false)
  const dragDepth = useRef(0)
  const fileInputRef = useRef(null)

  const [importingFolder, setImportingFolder] = useState(false)
  const [extractState, setExtractState] = useState({ processing: false, fileCount: 0, report: null, error: null })
  const [toast, setToast] = useState(null)

  // Theme management
  useEffect(() => {
    const apply = () => {
      document.documentElement.classList.toggle('dark', resolveIsDark(theme))
    }
    apply()
    localStorage.setItem('bill-studio-theme', theme)
    if (theme === 'system') {
      const mq = window.matchMedia('(prefers-color-scheme: dark)')
      mq.addEventListener('change', apply)
      return () => mq.removeEventListener('change', apply)
    }
  }, [theme])

  const showToast = useCallback((message, kind = 'success') => {
    setToast({ message, kind, id: Date.now() })
    setTimeout(() => {
      setToast((prev) => (prev && Date.now() - prev.id >= 2900 ? null : prev))
    }, 3200)
  }, [])

  const loadData = useCallback(async () => {
    try {
      const [ov, bl] = await Promise.all([api.overview(), api.bills()])
      setOverview(ov)
      setBills(bl.bills || [])
      setApiError(null)
    } catch (err) {
      setApiError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadData()
  }, [loadData])

  const processFiles = useCallback(async (fileList) => {
    const pdfs = Array.from(fileList || []).filter((f) => f.name.toLowerCase().endsWith('.pdf'))
    if (!pdfs.length) {
      showToast('Please drop or select PDF bill files', 'error')
      return
    }
    setExtractState({ processing: true, fileCount: pdfs.length, report: null, error: null })
    try {
      const report = await api.extractFiles(pdfs)
      setExtractState({ processing: false, fileCount: pdfs.length, report, error: null })
      await loadData()
    } catch (err) {
      setExtractState({ processing: false, fileCount: pdfs.length, report: null, error: err.message })
    }
  }, [loadData, showToast])

  const handleImportFolder = useCallback(async () => {
    setImportingFolder(true)
    setExtractState({ processing: true, fileCount: overview?.bills_folder_pdfs?.length || 1, report: null, error: null })
    try {
      const report = await api.importBillsFolder()
      setExtractState({ processing: false, fileCount: report.results.length, report, error: null })
      await loadData()
    } catch (err) {
      setExtractState({ processing: false, fileCount: 0, report: null, error: err.message })
    } finally {
      setImportingFolder(false)
    }
  }, [loadData, overview?.bills_folder_pdfs?.length])

  // Global drag-and-drop listeners
  useEffect(() => {
    const hasFiles = (e) => e.dataTransfer && Array.from(e.dataTransfer.types || []).includes('Files')
    const onEnter = (e) => {
      if (!hasFiles(e)) return
      e.preventDefault()
      dragDepth.current += 1
      setDragging(true)
    }
    const onOver = (e) => {
      if (!hasFiles(e)) return
      e.preventDefault()
    }
    const onLeave = (e) => {
      if (!hasFiles(e)) return
      dragDepth.current -= 1
      if (dragDepth.current <= 0) {
        dragDepth.current = 0
        setDragging(false)
      }
    }
    const onDrop = (e) => {
      if (!hasFiles(e)) return
      e.preventDefault()
      dragDepth.current = 0
      setDragging(false)
      if (e.dataTransfer.files?.length) {
        processFiles(e.dataTransfer.files)
      }
    }
    window.addEventListener('dragenter', onEnter)
    window.addEventListener('dragover', onOver)
    window.addEventListener('dragleave', onLeave)
    window.addEventListener('drop', onDrop)
    return () => {
      window.removeEventListener('dragenter', onEnter)
      window.removeEventListener('dragover', onOver)
      window.removeEventListener('dragleave', onLeave)
      window.removeEventListener('drop', onDrop)
    }
  }, [processFiles])

  const openFilePicker = () => fileInputRef.current?.click()

  const handleOpenConsumerBills = (consumerNo) => {
    setConsumerFilter(consumerNo)
    setActiveTab('bills')
  }

  const handleBillDeleted = async () => {
    setSelectedBillKey(null)
    showToast('Bill removed and Excel updated')
    await loadData()
  }

  return (
    <div className="relative min-h-screen">
      <div className="ambient-backdrop" aria-hidden="true" />

      {/* Hidden multi-file picker */}
      <input
        ref={fileInputRef}
        type="file"
        accept="application/pdf,.pdf"
        multiple
        className="hidden"
        onChange={(e) => {
          if (e.target.files?.length) {
            processFiles(e.target.files)
            e.target.value = ''
          }
        }}
      />

      <div className="relative z-10 flex min-h-screen flex-col">
        <Header
          activeTab={activeTab}
          onTabChange={(t) => {
            if (t !== 'bills') setConsumerFilter('')
            setActiveTab(t)
          }}
          onAddClick={openFilePicker}
          theme={theme}
          onThemeChange={setTheme}
          billCount={overview?.metrics?.total_bills || 0}
          customerCount={overview?.metrics?.total_consumers || 0}
        />

        <main className="flex-1">
          {loading ? (
            <div className="flex min-h-[60vh] flex-col items-center justify-center gap-3">
              <Loader2 className="h-6 w-6 animate-spin" style={{ color: 'var(--accent)' }} />
              <span className="text-[13.5px]" style={{ color: 'var(--ink-secondary)' }}>
                Loading Bill Studio…
              </span>
            </div>
          ) : apiError ? (
            <div className="mx-auto max-w-md px-6 py-24 text-center">
              <div
                className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl"
                style={{ background: 'var(--danger-soft)', color: 'var(--danger)' }}
              >
                <AlertCircle className="h-6 w-6" />
              </div>
              <h2 className="text-lg font-semibold" style={{ color: 'var(--ink-primary)' }}>
                Couldn&apos;t connect to local engine
              </h2>
              <p className="mt-1.5 text-[13.5px]" style={{ color: 'var(--ink-secondary)' }}>
                {apiError}
              </p>
              <button
                type="button"
                onClick={loadData}
                className="mt-5 cursor-pointer rounded-full px-5 py-2 text-[13.5px] font-medium text-white"
                style={{ background: 'var(--accent)' }}
              >
                Retry
              </button>
            </div>
          ) : (
            <AnimatePresence mode="wait">
              <motion.div
                key={activeTab}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -4 }}
                transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
              >
                {activeTab === 'overview' && (
                  <OverviewView
                    data={overview}
                    onAddClick={openFilePicker}
                    onImportFolder={handleImportFolder}
                    onInspectBill={setSelectedBillKey}
                    onNavigate={setActiveTab}
                    onOpenConsumerBills={handleOpenConsumerBills}
                    importingFolder={importingFolder}
                  />
                )}
                {activeTab === 'bills' && (
                  <BillsView
                    bills={bills}
                    consumers={overview?.consumers || []}
                    initialConsumer={consumerFilter}
                    onConsumerChange={setConsumerFilter}
                    onInspectBill={setSelectedBillKey}
                    onAddClick={openFilePicker}
                  />
                )}
                {activeTab === 'consumers' && (
                  <ConsumersView
                    consumers={overview?.consumers || []}
                    onOpenConsumerBills={handleOpenConsumerBills}
                    onInspectBill={setSelectedBillKey}
                  />
                )}
                {activeTab === 'export' && (
                  <ExportView
                    data={overview}
                    onRefresh={loadData}
                    onToast={showToast}
                  />
                )}
              </motion.div>
            </AnimatePresence>
          )}
        </main>
      </div>

      {/* Global Drag & Drop sheet */}
      <DragDropOverlay visible={dragging} />

      {/* Extraction Progress & Results Modal */}
      <ExtractionModal
        state={extractState}
        onClose={() => setExtractState({ processing: false, fileCount: 0, report: null, error: null })}
        onInspectBill={setSelectedBillKey}
      />

      {/* Slide-over Bill Inspector (with Side-by-Side PDF viewer) */}
      <BillInspector
        billKey={selectedBillKey}
        onClose={() => setSelectedBillKey(null)}
        onDeleted={handleBillDeleted}
      />

      {/* Floating Toast */}
      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: 18, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 12, scale: 0.96 }}
            transition={{ type: 'spring', stiffness: 450, damping: 32 }}
            className="glass-strong fixed bottom-6 left-1/2 z-50 flex -translate-x-1/2 items-center gap-2 rounded-full border px-4 py-2.5 text-[13px] font-medium"
            style={{
              borderColor: 'var(--hairline-strong)',
              boxShadow: 'var(--shadow-elevated)',
              color: 'var(--ink-primary)',
            }}
          >
            {toast.kind === 'error' ? (
              <AlertCircle className="h-4 w-4 shrink-0" style={{ color: 'var(--danger)' }} />
            ) : (
              <CheckCircle2 className="h-4 w-4 shrink-0" style={{ color: 'var(--green)' }} />
            )}
            <span>{toast.message}</span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
