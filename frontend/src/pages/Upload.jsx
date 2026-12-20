import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertCircle, ArrowRight, Loader2, SlidersHorizontal } from 'lucide-react'
import FileDropzone from '../components/FileDropzone.jsx'
import { runAnalysis, uploadInventory } from '../services/lambdaService.js'

const regions = [
  ['ap-south-1', 'Asia Pacific (Mumbai)'], ['ap-southeast-1', 'Asia Pacific (Singapore)'],
  ['ap-southeast-2', 'Asia Pacific (Sydney)'], ['ap-northeast-1', 'Asia Pacific (Tokyo)'],
  ['us-east-1', 'US East (N. Virginia)'], ['us-east-2', 'US East (Ohio)'],
  ['us-west-2', 'US West (Oregon)'], ['eu-west-1', 'Europe (Ireland)'], ['eu-central-1', 'Europe (Frankfurt)'],
]

export default function Upload() {
  const navigate = useNavigate()
  const [file, setFile] = useState(null)
  const [region, setRegion] = useState(import.meta.env.VITE_DEFAULT_REGION || 'ap-south-1')
  const [strategy, setStrategy] = useState('standard')
  const [headroom, setHeadroom] = useState(20)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [stage, setStage] = useState('')

  async function handleSubmit(event) {
    event.preventDefault()
    if (!file) { setError('Choose an inventory file first.'); return }
    setBusy(true); setError('')
    try {
      setStage('Creating a secure upload...')
      const uploaded = await uploadInventory(file, region, strategy, headroom / 100)
      setStage('Uploading inventory to private S3 storage...')
      // uploadInventory completes the S3 PUT before resolving.
      setStage('Adding analysis to the processing queue...')
      await runAnalysis(uploaded.job_id)
      navigate(`/results/${encodeURIComponent(uploaded.job_id)}`)
    } catch (err) {
      setError(err.message || 'Analysis could not be started. Check the deployed Lambda configuration.')
    } finally { setBusy(false); setStage('') }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div><p className="text-sm font-semibold text-indigo-300">NEW ANALYSIS</p><h1 className="mt-1 text-2xl font-bold text-white">Upload server inventory</h1><p className="mt-2 text-sm text-slate-400">Provide normalized server details. The parser supports CSV, XLSX, and JSON.</p></div>
      <form onSubmit={handleSubmit} className="space-y-6">
        <section className="rounded-2xl border border-slate-800 bg-slate-900 p-5 sm:p-6"><h2 className="mb-4 font-semibold text-white">1. Inventory file</h2><FileDropzone onFile={setFile} maxSizeMB={10} /><p className="mt-3 text-xs leading-5 text-slate-500">Required fields: server_id, allocated_vcpu, allocated_memory_gb. OS and CPU/memory P95 utilization are optional; OS defaults to Linux. Maximum file size: 10 MB.</p></section>
        <section className="rounded-2xl border border-slate-800 bg-slate-900 p-5 sm:p-6"><h2 className="mb-4 font-semibold text-white">2. Target configuration</h2>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm text-slate-300">AWS target region<select value={region} onChange={e => setRegion(e.target.value)} className="field mt-2">{regions.map(([value, label]) => <option key={value} value={value}>{label} ({value})</option>)}</select></label>
            <label className="block text-sm text-slate-300">Optimization strategy<select value={strategy} onChange={e => setStrategy(e.target.value)} className="field mt-2"><option value="standard">Standard performance</option><option value="performance_optimized">Performance optimized</option><option value="cost_optimized">Cost optimized</option></select></label>
          </div>
          <div className="mt-5 rounded-xl border border-slate-800 bg-slate-950/70 p-4"><div className="flex items-center justify-between"><label htmlFor="headroom" className="flex items-center gap-2 text-sm font-medium text-slate-200"><SlidersHorizontal size={16} /> Capacity headroom</label><span className="font-semibold text-indigo-300">{headroom}%</span></div><input id="headroom" type="range" min="0" max="50" step="5" value={headroom} onChange={e => setHeadroom(Number(e.target.value))} className="mt-4 w-full accent-indigo-500"/><div className="mt-1 flex justify-between text-xs text-slate-500"><span>0%</span><span>50%</span></div><p className="mt-2 text-xs text-slate-500">Applied after P95 utilization to provide additional capacity margin.</p></div>
        </section>
        {error && <div role="alert" className="flex gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300"><AlertCircle size={18} className="shrink-0" />{error}</div>}
        <button type="submit" disabled={busy || !file} className="primary-button w-full sm:w-auto">{busy ? <><Loader2 size={17} className="animate-spin" /> {stage || 'Processing...'}</> : <>Analyze inventory <ArrowRight size={17} /></>}</button>
      </form>
    </div>
  )
}
