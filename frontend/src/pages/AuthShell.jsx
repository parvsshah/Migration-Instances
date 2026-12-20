import React from 'react'
import { Cloud, Server } from 'lucide-react'

export default function AuthShell({ title, description, children, footer }) {
  return (
    <div className="min-h-screen bg-slate-950 px-4 py-10 text-slate-100 grid place-items-center">
      <div className="w-full max-w-md">
        <div className="mb-8 text-center">
          <div className="mx-auto mb-4 grid h-14 w-14 place-items-center rounded-2xl border border-indigo-400/30 bg-indigo-500/10 text-indigo-300"><Cloud size={27} /></div>
          <p className="text-sm font-semibold tracking-wide text-indigo-300">CLOUD INSTANCE MAPPER</p>
          <h1 className="mt-3 text-2xl font-bold text-white">{title}</h1>
          <p className="mt-2 text-sm leading-6 text-slate-400">{description}</p>
        </div>
        <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-6 shadow-2xl shadow-black/20">{children}</div>
        {footer && <div className="mt-5 text-center text-sm text-slate-400">{footer}</div>}
        <div className="mt-8 flex items-center justify-center gap-2 text-xs text-slate-600"><Server size={13} /> Inventory in. AWS recommendations out.</div>
      </div>
    </div>
  )
}
