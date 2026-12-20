import React, { useState, useCallback } from 'react'
import { Upload, File, X } from 'lucide-react'
import { formatBytes } from '../utils/fileUtils.js'

export default function FileDropzone({ onFile, accept = '.csv,.xlsx,.json', maxSizeMB = 10 }) {
  const [isDragging, setIsDragging] = useState(false)
  const [file, setFile] = useState(null)
  const [error, setError] = useState(null)

  const validateFile = (f) => {
    const ext = f.name.toLowerCase().split('.').pop()
    const allowed = ['csv', 'xlsx', 'json']
    if (!allowed.includes(ext)) {
      return `File type .${ext} is not supported. Use CSV, XLSX, or JSON.`
    }
    if (f.size > maxSizeMB * 1024 * 1024) {
      return `File size ${formatBytes(f.size)} exceeds the ${maxSizeMB}MB limit.`
    }
    return null
  }

  const handleFile = useCallback((f) => {
    const err = validateFile(f)
    if (err) {
      setError(err)
      return
    }
    setError(null)
    setFile(f)
    onFile(f)
  }, [onFile, maxSizeMB])

  const onDrop = useCallback((e) => {
    e.preventDefault()
    setIsDragging(false)
    const f = e.dataTransfer.files?.[0]
    if (f) handleFile(f)
  }, [handleFile])

  const onDragOver = (e) => { e.preventDefault(); setIsDragging(true) }
  const onDragLeave = () => setIsDragging(false)

  const onInputChange = (e) => {
    const f = e.target.files?.[0]
    if (f) handleFile(f)
  }

  const clear = () => {
    setFile(null)
    setError(null)
    onFile(null)
  }

  return (
    <div>
      {!file ? (
        <label
          className={`flex flex-col items-center justify-center w-full h-40 border-2 border-dashed rounded-xl cursor-pointer transition-colors ${
            isDragging
              ? 'border-indigo-400 bg-indigo-900/20'
              : 'border-slate-600 hover:border-slate-500 bg-slate-800/50 hover:bg-slate-800'
          }`}
          onDrop={onDrop}
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
        >
          <Upload size={28} className="text-slate-400 mb-2" />
          <p className="text-sm text-slate-300">
            <span className="text-indigo-400 font-medium">Click to upload</span> or drag and drop
          </p>
          <p className="text-xs text-slate-500 mt-1">CSV, XLSX, or JSON (max {maxSizeMB}MB)</p>
          <input type="file" className="hidden" accept={accept} onChange={onInputChange} />
        </label>
      ) : (
        <div className="flex items-center gap-3 p-4 bg-slate-800 border border-slate-700 rounded-xl">
          <File size={20} className="text-indigo-400 flex-shrink-0" />
          <div className="flex-1 min-w-0">
            <p className="text-sm font-medium text-white truncate">{file.name}</p>
            <p className="text-xs text-slate-400">{formatBytes(file.size)}</p>
          </div>
          <button type="button" onClick={clear} className="text-slate-400 hover:text-white p-1 rounded-md hover:bg-slate-700">
            <X size={16} />
          </button>
        </div>
      )}
      {error && <p className="mt-2 text-sm text-red-400">{error}</p>}
    </div>
  )
}
