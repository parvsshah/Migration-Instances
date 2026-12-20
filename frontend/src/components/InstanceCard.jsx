import React from 'react'
import { Star, Cpu, MemoryStick, Zap } from 'lucide-react'
import { formatCurrency, formatVCPU, formatMemory } from '../utils/formatters.js'

export default function InstanceCard({ instance, isRecommended = false }) {
  if (!instance || !instance.instance_type) return null
  return (
    <div className={`rounded-xl p-5 border ${
      isRecommended
        ? 'border-indigo-500 bg-indigo-900/20'
        : 'border-slate-700 bg-slate-800'
    }`}>
      {isRecommended && (
        <div className="flex items-center gap-1.5 text-xs text-indigo-400 font-medium mb-3">
          <Star size={12} fill="currentColor" /> Recommended
        </div>
      )}
      <h3 className="text-lg font-bold text-white">{instance.instance_type}</h3>
      <p className="text-slate-400 text-sm mb-4">{instance.instance_family || ''}</p>

      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="flex items-center gap-2">
          <Cpu size={14} className="text-slate-400" />
          <span className="text-sm text-slate-300">{formatVCPU(instance.vcpu)}</span>
        </div>
        <div className="flex items-center gap-2">
          <MemoryStick size={14} className="text-slate-400" />
          <span className="text-sm text-slate-300">{formatMemory(instance.memory_gb)}</span>
        </div>
        {instance.network_performance && (
          <div className="flex items-center gap-2 col-span-2">
            <Zap size={14} className="text-slate-400" />
            <span className="text-xs text-slate-400">{instance.network_performance}</span>
          </div>
        )}
      </div>

      <div className="border-t border-slate-700 pt-3">
        <div className="flex justify-between items-center">
          <span className="text-xs text-slate-400">Hourly</span>
          <span className="text-sm font-medium text-white">
            {instance.hourly_price != null ? formatCurrency(instance.hourly_price) : 'N/A'}
          </span>
        </div>
        <div className="flex justify-between items-center mt-1">
          <span className="text-xs text-slate-400">Monthly (730h)</span>
          <span className="text-sm font-bold text-emerald-400">
            {instance.monthly_price != null ? formatCurrency(instance.monthly_price) : 'N/A'}
          </span>
        </div>
      </div>
    </div>
  )
}
