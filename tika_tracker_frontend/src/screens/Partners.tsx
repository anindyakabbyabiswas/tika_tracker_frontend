import { useEffect, useState } from 'react'
import { Bell, Building2, CalendarClock, Check, CheckCircle2, Download, EyeOff, Lock, Search, Send, ShieldCheck, Syringe, UsersRound, X } from 'lucide-react'
import { Card } from '../components/Shell'
import { companyPolicy, departments, employer, workers, type WorkerStatus } from '../data/mock'

const fmt = (d: Date) => d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
const tk = (n: number) => `Tk ${n.toLocaleString('en-IN')}`

function Modal({ onClose, children }: { onClose: () => void; children: React.ReactNode }) {
  useEffect(() => { const k = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }; window.addEventListener('keydown', k); return () => window.removeEventListener('keydown', k) }, [onClose])
  return <div className="modal-backdrop" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}><div className="modal" role="dialog" aria-modal="true"><button className="modal-close" onClick={onClose} aria-label="Close"><X size={18}/></button>{children}</div></div>
}
function Stat({ label, value, sub, Icon, color }: { label: string; value: string; sub: string; Icon: typeof Bell; color: string }) {
  return <Card className="kpi-card"><span className={`kpi-icon ${color}`}><Icon size={18}/></span><span className="kpi-label">{label}</span><strong>{value}</strong><small>{sub}</small></Card>
}
function PlanCard({ title, line, total, note, per = 'month' }: { title: string; line: string; total: string; note: string; per?: string }) {
  return <Card className="plan-card"><div className="eyebrow">YOUR PLAN</div><b>{title}</b><span>{line}</span><strong>{total}<small> / {per}</small></strong><p>{note}</p></Card>
}

/* ------------------------------ Employer ------------------------------ */
const workerLabel: Record<WorkerStatus, string> = { compliant: 'Compliant', due: 'Due soon', overdue: 'Overdue', private: 'Not shared' }
const workerClass: Record<WorkerStatus, string> = { compliant: 'good', due: 'soon', overdue: 'late', private: 'muted' }

export function EmployerPortal({ notify }: { notify: (m: string) => void }) {
  const [filter, setFilter] = useState<'all' | WorkerStatus>('all')
  const [q, setQ] = useState('')
  const [reminded, setReminded] = useState<string[]>([])
  const [camp, setCamp] = useState<string | null>(null)
  const [modal, setModal] = useState(false)
  const rows = workers.filter(w => (filter === 'all' || w.status === filter) && (w.name + w.empId + w.dept).toLowerCase().includes(q.toLowerCase()))
  const needAction = workers.filter(w => w.status === 'due' || w.status === 'overdue')
  const overall = Math.round(departments.reduce((s, d) => s + d.covered * d.workers, 0) / employer.workers)
  const remindAll = () => { setReminded(needAction.map(w => w.empId)); notify(`Bangla SMS reminders queued for ${needAction.length} workers (demo)`) }

  return <main className="content clinic-content">
    <div className="clinic-top"><div><div className="eyebrow">EMPLOYER PORTAL · {employer.site.toUpperCase()}</div><h1>{employer.name}</h1><p>Staff vaccine compliance at a glance. You see status only, never medical details.</p></div>
      <div className="clinic-actions"><button className="btn outline" onClick={() => { notify('Compliance report ready to print (demo)'); setTimeout(() => window.print(), 300) }}><Download size={16}/> Compliance report</button><button className="btn primary" onClick={() => setModal(true)}><CalendarClock size={15}/> Book on-site vaccine camp</button></div></div>
    {camp && <div className="info-banner"><CheckCircle2 size={18}/><span><b>On-site camp booked for {camp}</b><small>Partner clinic: Mugda Ward 7 Clinic · Workers due get an SMS 3 days before.</small></span></div>}
    <div className="kpi-grid four">
      <Stat label="Workers enrolled" value={employer.workers.toLocaleString('en-IN')} sub="92% shared their status" Icon={UsersRound} color="blue-bg"/>
      <Stat label="Fully compliant" value={`${overall}%`} sub="Target: 90% by March" Icon={ShieldCheck} color="green-bg"/>
      <Stat label="Due this month" value="96" sub="Reminders sent automatically" Icon={CalendarClock} color="amber-bg"/>
      <Stat label="Overdue" value="38" sub="Need a nudge from HR" Icon={Bell} color="red-bg"/>
    </div>
    <div className="clinic-main-grid">
      <Card className="overdue-table-card">
        <div className="table-heading"><div><div className="eyebrow">WORKFORCE</div><h2>Who needs a dose</h2></div>
          <div className="filter-chips" role="group" aria-label="Filter workers">{(['all', 'overdue', 'due', 'compliant', 'private'] as const).map(f => <button key={f} className={filter === f ? 'active' : ''} aria-pressed={filter === f} onClick={() => setFilter(f)}>{f === 'all' ? 'All' : workerLabel[f]}</button>)}</div></div>
        <div className="table-tools"><div className="search-field"><Search size={15}/><input placeholder="Search workers" aria-label="Search workers" value={q} onChange={e => setQ(e.target.value)}/></div><button className="btn soft" onClick={remindAll} disabled={reminded.length === needAction.length}><Send size={14}/> {reminded.length === needAction.length ? 'Reminders sent' : `Remind ${needAction.length} workers`}</button></div>
        <div className="table-wrap"><table className="emp-table"><thead><tr><th>WORKER</th><th>DEPARTMENT</th><th>STATUS</th><th>NEXT STEP</th><th></th></tr></thead><tbody>
          {rows.length === 0 && <tr><td colSpan={5} className="table-empty">No workers match this filter.</td></tr>}
          {rows.map(w => <tr key={w.empId}><td><b>{w.name}</b><small>{w.empId}</small></td><td>{w.dept}</td><td><span className={`status-tag ${workerClass[w.status]}`}>{w.status === 'private' && <EyeOff size={11}/>} {workerLabel[w.status]}</span></td><td className="wrap-cell">{w.next}</td>
            <td>{(w.status === 'due' || w.status === 'overdue') && <button className={`table-action ${reminded.includes(w.empId) ? 'done' : ''}`} onClick={() => { setReminded(r => [...new Set([...r, w.empId])]); notify(`Reminder sent to ${w.name} (demo)`) }}>{reminded.includes(w.empId) ? <><Check size={13}/> Sent</> : 'Remind'}</button>}</td></tr>)}
        </tbody></table></div>
        <div className="clinic-bottom-note"><Lock size={14}/> Workers choose whether to share. HR sees a status, not diagnoses or vaccine cards.</div>
      </Card>
      <div className="clinic-side">
        <Card className="chart-card"><div className="chart-heading"><div><div className="eyebrow">BY DEPARTMENT</div><h3>Compliance</h3></div><span className="chart-key"><i/> % compliant</span></div>
          <div className="dept-bars">{departments.map(d => <div className="dept-bar" key={d.name}><span><b>{d.name}</b><small>{d.workers} workers</small></span><div className="bar-track"><i className={d.covered < 75 ? 'low' : ''} style={{ width: `${d.covered}%` }}/></div><em>{d.covered}%</em></div>)}</div></Card>
        <Card className="policy-card"><div className="eyebrow">COMPANY POLICY · SAMPLE</div><h3>Required vaccines</h3>{companyPolicy.map(p => <div className="policy-row" key={p.vaccine}><Syringe size={15}/><span><b>{p.vaccine}</b><small>{p.who} · {p.note}</small></span></div>)}</Card>
        <PlanCard title="Employer Compliance" line={`${employer.workers.toLocaleString('en-IN')} workers × ${tk(employer.pricePerWorker)}`} total={tk(employer.workers * employer.pricePerWorker)} note="Includes SMS reminders, camp booking and monthly compliance reports."/>
      </div>
    </div>
    {modal && <Modal onClose={() => setModal(false)}><div className="modal-icon green-bg"><Building2 size={21}/></div><div className="eyebrow">ON-SITE CAMP</div><h2>Bring the clinic to the factory</h2><p>A partner clinic vaccinates workers during shift breaks. Workers who are due are invited by SMS.</p>
      <label className="field-label" htmlFor="camp-date">Date</label><input id="camp-date" className="input" type="date" defaultValue="2026-12-14"/>
      <label className="field-label" htmlFor="camp-vax">Vaccine</label><select id="camp-vax" className="input"><option>Td (tetanus-diphtheria)</option><option>Hepatitis B</option><option>Typhoid</option></select>
      <div className="modal-note"><UsersRound size={15}/> 96 workers are due this month. A camp of this size takes about 4 hours.</div>
      <div className="modal-actions"><button className="btn outline" onClick={() => setModal(false)}>Cancel</button><button className="btn primary" onClick={() => { const v = (document.getElementById('camp-date') as HTMLInputElement).value; setCamp(fmt(new Date(v))); setModal(false); notify('Camp booked (demo)') }}>Book camp <Check size={15}/></button></div></Modal>}
  </main>
}
