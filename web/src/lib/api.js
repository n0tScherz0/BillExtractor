async function request(path, options = {}) {
  const res = await fetch(path, options)
  if (!res.ok) {
    let message = `Request failed (${res.status})`
    try {
      const data = await res.json()
      if (data?.detail) message = data.detail
    } catch {}
    throw new Error(message)
  }
  return res.json()
}

export const api = {
  health: () => request('/api/health'),
  settings: () => request('/api/settings'),
  pickExportDir: () => request('/api/settings/pick-export-dir', { method: 'POST' }),
  setExportDir: (export_dir, rebuild_now = true) =>
    request('/api/settings/export-dir', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ export_dir, rebuild_now }),
    }),
  resetExportDir: () => request('/api/settings/reset-export-dir', { method: 'POST' }),
  pickBillsDir: () => request('/api/settings/pick-bills-dir', { method: 'POST' }),
  setBillsDir: (bills_dir) =>
    request('/api/settings/bills-dir', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ bills_dir }),
    }),
  resetBillsDir: () => request('/api/settings/reset-bills-dir', { method: 'POST' }),
  overview: () => request('/api/overview'),
  bills: (params = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v)
    })
    const query = qs.toString()
    return request(`/api/bills${query ? `?${query}` : ''}`)
  },
  billDetail: (key) => request(`/api/bills/${encodeURIComponent(key)}`),
  deleteBill: (key) => request(`/api/bills/${encodeURIComponent(key)}`, { method: 'DELETE' }),
  extractFiles: (files) => {
    const fd = new FormData()
    Array.from(files).forEach((f) => fd.append('files', f))
    return request('/api/extract', { method: 'POST', body: fd })
  },
  importBillsFolder: () => request('/api/import-bills-folder', { method: 'POST' }),
  rebuildExcel: () => request('/api/excel/rebuild', { method: 'POST' }),
  openTarget: (target) =>
    request('/api/open', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ target }),
    }),
  resetStore: () =>
    request('/api/store/reset', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirm: true }),
    }),
  audit: () => request('/api/audit'),
  pdfPageUrl: (key, pageIdx, dpi = 150) =>
    `/api/bills/${encodeURIComponent(key)}/pdf-page/${pageIdx}?dpi=${dpi}`,
  excelDownloadUrl: () => '/api/excel/download',
}
