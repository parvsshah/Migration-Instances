export function formatCurrency(amount, currency = 'USD') {
  if (amount === null || amount === undefined) return 'N/A'
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 4,
  }).format(amount)
}

export function formatVCPU(n) {
  return `${n} vCPU`
}

export function formatMemory(gb) {
  return `${gb} GiB`
}

export function formatDate(isoString) {
  if (!isoString) return 'N/A'
  return new Date(isoString).toLocaleDateString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function strategyLabel(s) {
  const labels = {
    standard: 'Standard Performance',
    performance: 'Performance Optimized',
    cost: 'Cost Optimized',
  }
  return labels[s] || s
}

export function statusColor(status) {
  const colors = {
    uploaded: 'text-blue-400',
    analyzing: 'text-yellow-400',
    completed: 'text-emerald-400',
    failed: 'text-red-400',
  }
  return colors[status] || 'text-slate-400'
}
