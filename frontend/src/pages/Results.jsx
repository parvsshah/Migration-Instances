import React from 'react'
import { Link, useParams } from 'react-router-dom'
import { AlertCircle, ArrowLeft, Loader2, RefreshCw } from 'lucide-react'
import { useAnalysis } from '../hooks/useAnalysis.js'
import InstanceCard from '../components/InstanceCard.jsx'
import ResourceBar from '../components/ResourceBar.jsx'
import { strategyLabel } from '../utils/formatters.js'

function resultRows(payload) {
  if (Array.isArray(payload?.results)) return payload.results
  if (Array.isArray(payload?.mappings)) return payload.mappings
  if (Array.isArray(payload?.items)) return payload.items
  if (payload?.result) return Array.isArray(payload.result) ? payload.result : [payload.result]
  if (payload?.mapping) return [payload.mapping]
  return []
}

export default function Results() {
  const { jobId } = useParams()
  const { data, loading, error, refetch } = useAnalysis(jobId)
  const rows = resultRows(data)

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4"><div><Link to="/" className="inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white"><ArrowLeft size={15}/> Dashboard</Link><h1 className="mt-3 text-2xl font-bold text-white">Analysis results</h1><p className="mt-1 text-sm text-slate-500">Job ID: <span className="font-mono">{jobId}</span></p></div><button onClick={refetch} className="secondary-button"><RefreshCw size={15}/> Refresh</button></div>
      {loading && <div className="rounded-2xl border border-slate-800 bg-slate-900 p-10 text-center text-slate-300"><Loader2 className="mx-auto mb-3 animate-spin" size={24}/>Loading analysis results…</div>}
      {error && <div role="alert" className="flex gap-3 rounded-xl border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200"><AlertCircle size={18} className="shrink-0"/><div><p className="font-medium">Unable to load this analysis</p><p className="mt-1 text-amber-200/70">{error}</p><p className="mt-2 text-xs text-amber-200/60">The results handler must be deployed and the job reference must be valid.</p></div></div>}
      {!loading && !error && data && <>
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-4 text-sm text-slate-300">Status: <span className="font-semibold text-indigo-300">{data.status || data.job_status || 'Results received'}</span>{data.optimization_strategy && <span className="ml-3 text-slate-500">{strategyLabel(data.optimization_strategy)}</span>}</div>
        {data.status === 'failed' ? <div role="alert" className="rounded-2xl border border-red-500/30 bg-red-500/10 p-6"><h2 className="font-semibold text-red-200">Analysis failed</h2><p className="mt-2 text-sm text-red-100/80">{data.error || 'The inventory could not be analyzed. Please review the file and try again.'}</p><p className="mt-3 text-xs text-red-100/60">You can return to the upload page and submit a corrected inventory.</p><Link to="/upload" className="secondary-button mt-4 inline-flex">Upload another inventory</Link></div> : (data.status === 'queued' || data.status === 'analyzing') ? <div className="rounded-2xl border border-indigo-500/20 bg-slate-900 p-8 text-center"><Loader2 className="mx-auto mb-3 animate-spin text-indigo-300" size={26}/><h2 className="font-semibold text-white">{data.status === 'queued' ? 'Analysis is queued' : 'Analysis is in progress'}</h2><p className="mt-2 text-sm text-slate-400">{data.message || 'Your inventory is being evaluated against the AWS EC2 catalog and pricing.'}</p><p className="mt-3 text-xs text-slate-500">This page checks for updated results automatically.</p></div> : rows.length ? <div className="space-y-5">{rows.map((row, index) => {
          const recommendation = row.recommendation?.instance || row.recommendation || row.recommended_instance || row.best_match || null
          const requirements = row.requirements || {}
          const alternatives = row.alternatives || []
          return <article key={row.server_id || index} className="rounded-2xl border border-slate-800 bg-slate-900 p-5 sm:p-6"><div className="mb-5"><p className="text-xs font-semibold uppercase tracking-wide text-indigo-300">Server {row.server_id || index + 1}</p><h2 className="mt-1 text-lg font-bold text-white">{row.server_name || row.server_id || `Inventory record ${index + 1}`}</h2><p className="mt-1 text-sm text-slate-500">{row.optimization_strategy ? strategyLabel(row.optimization_strategy) : ''}</p></div>
            {recommendation ? <div className="grid gap-4 lg:grid-cols-2"><InstanceCard instance={{ ...recommendation, hourly_price: recommendation.hourly_price ?? recommendation.on_demand_price_usd, monthly_price: recommendation.monthly_price ?? (recommendation.on_demand_price_usd != null ? recommendation.on_demand_price_usd * 730 : undefined) }} isRecommended/><div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4"><h3 className="mb-4 font-semibold text-white">Resource sizing</h3><ResourceBar label="vCPU" allocated={requirements.allocated_vcpu || row.allocated_vcpu || 0} required={requirements.required_vcpu || 0} recommended={recommendation.vcpu || 0}/><ResourceBar label="Memory" allocated={requirements.allocated_memory_gb || row.allocated_memory_gb || 0} required={requirements.required_memory_gb || 0} recommended={recommendation.memory_gb || 0} unit="GiB"/></div></div> : <pre className="overflow-auto rounded-lg bg-slate-950 p-4 text-xs text-slate-300">{JSON.stringify(row, null, 2)}</pre>}
            {alternatives.length > 0 && <div className="mt-5"><h3 className="mb-3 font-semibold text-white">Alternative matches</h3><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{alternatives.map((item, i) => <InstanceCard key={item.instance_type || i} instance={item}/>)}</div></div>}
            {row.warnings?.length > 0 && <ul className="mt-4 list-disc space-y-1 pl-5 text-sm text-amber-300">{row.warnings.map((warning, i) => <li key={i}>{warning}</li>)}</ul>}
            {row.selection_reason?.length > 0 && <div className="mt-4 text-sm text-slate-400"><p className="mb-1 font-medium text-slate-300">Why this instance?</p><ul className="list-disc space-y-1 pl-5">{row.selection_reason.map((reason, i) => <li key={i}>{reason}</li>)}</ul></div>}
          </article>
        })}</div> : <div className="rounded-2xl border border-slate-800 bg-slate-900 p-6"><h2 className="font-semibold text-white">Response received</h2><p className="mt-2 text-sm text-slate-400">The backend returned data, but it does not match a recognized results collection yet.</p><pre className="mt-4 overflow-auto rounded-lg bg-slate-950 p-4 text-xs text-slate-300">{JSON.stringify(data, null, 2)}</pre></div>}
      </>}
      {!loading && !error && !data && <div className="rounded-2xl border border-slate-800 bg-slate-900 p-8 text-center"><p className="text-slate-300">No result payload was returned for this job.</p><button onClick={refetch} className="secondary-button mt-4">Try again</button></div>}
    </div>
  )
}
