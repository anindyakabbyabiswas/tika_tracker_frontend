import type { Baby } from 'lucide-react'
import type { Person } from '../data/mock'
import { Card } from '../components/Shell'

export type Screen = 'landing' | 'register' | 'home' | 'family' | 'profile-person' | 'rabies' | 'scan' | 'reminders' | 'adult' | 'clinic' | 'digital' | 'alerts' | 'profile' | 'employer' | 'agency'
export const screens: Screen[] = ['landing', 'register', 'home', 'family', 'profile-person', 'rabies', 'scan', 'reminders', 'adult', 'clinic', 'digital', 'alerts', 'profile', 'employer', 'agency']
export const statusLabel: Record<Person['status'], string> = { 'up-to-date': 'Up to date', 'due-soon': 'Due soon', 'due-today': 'Due tomorrow', overdue: 'Needs attention' }
export const statusClass: Record<Person['status'], string> = { 'up-to-date': 'good', 'due-soon': 'soon', 'due-today': 'today', overdue: 'late' }
export const initials = (name: string) => name.split(' ').map(x => x[0]).slice(0, 2).join('')
export const greeting = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening' }
export const ALERT_COUNT = 2
export const days = (n: number) => `${n} day${n === 1 ? '' : 's'}`
export function ScanSteps({ at }: { at: number }) { return <div className="step-dots" aria-label={`Step ${at + 1} of 3`}>{['1 · Person', '2 · Photo', '3 · Check'].map((x, i) => <span key={x} className={i <= at ? 'on' : ''}>{x}</span>)}</div> }
export function Kpi({label,value,delta,Icon,color}:{label:string;value:string;delta:string;Icon:typeof Baby;color:string}) { return <Card className="kpi-card"><span className={`kpi-icon ${color}`}><Icon size={18}/></span><span className="kpi-label">{label}</span><strong>{value}</strong><small>{delta}</small></Card> }
