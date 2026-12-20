import React from 'react'
import { Link, useLocation } from 'react-router-dom'
import { CloudLightning, LayoutDashboard, Upload } from 'lucide-react'

export default function Navbar() {
  const location = useLocation()
  const links = [
    { to: '/', label: 'Dashboard', Icon: LayoutDashboard },
    { to: '/upload', label: 'Upload', Icon: Upload },
  ]

  return (
    <nav className="border-b border-slate-700 bg-slate-800 px-4 py-3">
      <div className="mx-auto flex max-w-7xl items-center justify-between">
        <Link to="/" className="flex items-center gap-2 text-lg font-bold text-indigo-400">
          <CloudLightning size={22} /> Cloud Instance Mapper
        </Link>
        <div className="flex gap-1">
          {links.map(({ to, label, Icon }) => (
            <Link key={to} to={to} className={`flex items-center gap-1.5 rounded-md px-3 py-2 text-sm transition-colors ${location.pathname === to ? 'bg-indigo-600 text-white' : 'text-slate-300 hover:bg-slate-700 hover:text-white'}`}>
              <Icon size={15} /> {label}
            </Link>
          ))}
        </div>
        <span className="hidden text-xs text-slate-500 sm:block">Public access · No account required</span>
      </div>
    </nav>
  )
}
