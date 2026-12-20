import React from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, BarChart3, Cloud, FileSpreadsheet, ShieldCheck } from 'lucide-react'
import StatCard from '../components/StatCard.jsx'

const steps = [
  { n: '01', title: 'Upload your inventory', body: 'Provide a CSV, XLSX, or JSON export with server capacity and utilization data.' },
  { n: '02', title: 'Choose your sizing strategy', body: 'Balance cost and performance with a configurable capacity headroom.' },
  { n: '03', title: 'Review AWS matches', body: 'Compare recommended EC2 families, resource fit, estimated prices, and warnings.' },
]

export default function Dashboard() {
  return (
    <div className="space-y-8">
      <section className="relative overflow-hidden rounded-3xl border border-indigo-400/20 bg-gradient-to-br from-indigo-950 via-slate-900 to-slate-900 p-7 sm:p-10">
        <div className="absolute -right-12 -top-16 h-64 w-64 rounded-full bg-indigo-500/10 blur-3xl" />
        <div className="relative max-w-2xl">
          <span className="inline-flex items-center gap-2 rounded-full border border-indigo-300/20 bg-indigo-300/10 px-3 py-1 text-xs font-medium text-indigo-200"><Cloud size={14} /> Cloud migration planning</span>
          <h1 className="mt-5 text-3xl font-bold tracking-tight text-white sm:text-4xl">Find the right EC2 fit for every server.</h1>
          <p className="mt-4 max-w-xl leading-7 text-slate-300">Turn your existing infrastructure inventory into clear AWS instance recommendations using allocated capacity, utilization, and your preferred optimization strategy.</p>
          <Link to="/upload" className="primary-button mt-7 inline-flex">Start an analysis <ArrowRight size={17} /></Link>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard title="Input formats" value="3 supported" subtitle="CSV · XLSX · JSON" icon={FileSpreadsheet} color="blue" />
        <StatCard title="Sizing signals" value="CPU + memory P95" subtitle="Independent utilization percentiles" icon={BarChart3} color="indigo" />
        <StatCard title="Target platform" value="Amazon EC2" subtitle="Region-aware instance matching" icon={ShieldCheck} color="emerald" />
      </section>

      <section>
        <div className="mb-4"><p className="text-sm font-semibold text-indigo-300">HOW IT WORKS</p><h2 className="mt-1 text-xl font-bold text-white">From inventory to recommendations</h2></div>
        <div className="grid gap-4 md:grid-cols-3">{steps.map(step => <div key={step.n} className="rounded-2xl border border-slate-800 bg-slate-900 p-5"><p className="text-sm font-bold text-indigo-300">{step.n}</p><h3 className="mt-3 font-semibold text-white">{step.title}</h3><p className="mt-2 text-sm leading-6 text-slate-400">{step.body}</p></div>)}</div>
      </section>
      <p className="text-xs text-slate-600">Pricing and recommendations will be shown only when the backend can retrieve matching AWS catalog and pricing data.</p>
    </div>
  )
}
