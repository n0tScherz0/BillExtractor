const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
})

const inrCompact = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 0,
  maximumFractionDigits: 0,
})

const numFormatter = new Intl.NumberFormat('en-IN', {
  maximumFractionDigits: 2,
})

export function formatINR(value, { compact = false, showSign = false } = {}) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  const n = Number(value)
  const formatted = (compact ? inrCompact : inrFormatter).format(Math.abs(n))
  if (n < 0) return `−${formatted}`
  if (showSign && n > 0) return `+${formatted}`
  return formatted
}

export function formatUnits(value, suffix = 'kWh') {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  const text = numFormatter.format(Number(value))
  return suffix ? `${text} ${suffix}` : text
}

export function formatNumber(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return '—'
  return numFormatter.format(Number(value))
}

const MONTH_NAMES = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const MONTH_LONG = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
]

export function formatMonth(monthStr, long = false) {
  if (!monthStr) return '—'
  const m = String(monthStr).match(/^(\d{4})-(\d{2})/)
  if (!m) return monthStr
  const idx = parseInt(m[2], 10) - 1
  if (idx < 0 || idx > 11) return monthStr
  return `${long ? MONTH_LONG[idx] : MONTH_NAMES[idx]} ${m[1]}`
}

export function formatDate(dateStr) {
  if (!dateStr) return '—'
  const m = String(dateStr).match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return dateStr
  const idx = parseInt(m[2], 10) - 1
  return `${parseInt(m[3], 10)} ${MONTH_NAMES[idx]} ${m[1]}`
}

export function formatTimestamp(ts) {
  if (!ts) return '—'
  const d = new Date(ts)
  if (Number.isNaN(d.getTime())) return ts
  return d.toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

export function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return '0 B'
  const units = ['B', 'KB', 'MB', 'GB']
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1)
  return `${(bytes / 1024 ** i).toFixed(i === 0 ? 0 : 1)} ${units[i]}`
}

export function titleCase(str) {
  if (!str) return ''
  return str.charAt(0).toUpperCase() + str.slice(1)
}
