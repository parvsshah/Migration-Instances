import React from 'react'

export default function ResourceBar({ label, allocated, required, recommended, unit = '' }) {
  const max = Math.max(Number(allocated) || 0, Number(required) || 0, Number(recommended) || 0, 0.01) * 1.1
  const pct = (val) => Math.min(100, Math.round((val / max) * 100))

  const bars = [
    { label: 'Allocated', value: allocated, color: 'bg-slate-500' },
    { label: 'Required', value: required, color: 'bg-amber-500' },
    { label: 'Recommended', value: recommended, color: 'bg-indigo-500' },
  ]

  return (
    <div className="mb-4">
      <p className="text-sm font-medium text-slate-300 mb-2">{label}</p>
      {bars.map(({ label: l, value, color }) => (
        <div key={l} className="flex items-center gap-3 mb-1.5">
          <span className="text-xs text-slate-400 w-24 flex-shrink-0">{l}</span>
          <div className="flex-1 bg-slate-700 rounded-full h-2.5">
            <div
              className={`${color} h-2.5 rounded-full transition-all duration-500`}
              style={{ width: `${pct(value)}%` }}
            />
          </div>
          <span className="text-xs text-slate-300 w-16 text-right flex-shrink-0">
            {(Number(value) || 0).toFixed(2)} {unit}
          </span>
        </div>
      ))}
    </div>
  )
}
