import { useLayoutEffect, useRef, useState } from 'react'
import { HeartPulse } from 'lucide-react'
import type { Person } from '../data/mock'

const statusClass: Record<Person['status'], string> = { 'up-to-date': 'good', 'due-soon': 'soon', 'due-today': 'today', overdue: 'late' }
const initials = (name: string) => name.split(' ').map(x => x[0]).slice(0, 2).join('')
const shortRelation = (r: string) => r.split(' · ')[0]

/**
 * Family tree laid out by generation. Connector lines are measured from the
 * rendered avatars, so they stay correct at every screen size and for any
 * household shape (spouses, single parents, any number of children).
 */
export function FamilyTree({ people, onOpen, caregiverId }: { people: Person[]; onOpen: (p: Person) => void; caregiverId?: string }) {
  const wrap = useRef<HTMLDivElement>(null)
  const [d, setD] = useState('')
  const gens = [...new Set(people.map(p => p.gen))].sort((a, b) => a - b)
  // Put a person with parents in the tree before their spouse, so they sit under their own parents.
  const row = (g: number) => people.filter(p => p.gen === g).sort((a, b) => Number(!!b.parents?.length && g > 0 && !!b.spouse) - Number(!!a.parents?.length && g > 0 && !!a.spouse))

  useLayoutEffect(() => {
    const el = wrap.current
    if (!el) return
    const draw = () => {
      const box = el.getBoundingClientRect()
      const at = (id: string) => {
        const a = el.querySelector(`[data-avatar="${id}"]`)?.getBoundingClientRect()
        const n = el.querySelector(`[data-node="${id}"]`)?.getBoundingClientRect()
        if (!a || !n) return null
        return { x: a.left - box.left + a.width / 2, cy: a.top - box.top + a.height / 2, top: a.top - box.top, l: a.left - box.left, r: a.right - box.left, bottom: n.bottom - box.top }
      }
      const parts: string[] = []
      // Spouse links
      people.forEach((p, i) => {
        if (!p.spouse) return
        const j = people.findIndex(q => q.id === p.spouse)
        if (j < i) return
        const A = at(p.id), B = at(p.spouse)
        if (!A || !B) return
        const [L, R] = A.x < B.x ? [A, B] : [B, A]
        parts.push(`M${L.r + 4} ${L.cy}H${R.l - 4}`)
      })
      // Parent → children links, grouped by the same set of parents
      const groups = new Map<string, Person[]>()
      people.forEach(p => { if (p.parents?.length) { const k = [...p.parents].sort().join('|'); groups.set(k, [...(groups.get(k) ?? []), p]) } })
      groups.forEach((kids, key) => {
        const ps = key.split('|').map(at).filter(Boolean) as NonNullable<ReturnType<typeof at>>[]
        const cs = kids.map(k => at(k.id)).filter(Boolean) as NonNullable<ReturnType<typeof at>>[]
        if (!ps.length || !cs.length) return
        const couple = ps.length === 2
        const sx = couple ? (ps[0].x + ps[1].x) / 2 : ps[0].x
        const sy = couple ? ps[0].cy : ps[0].bottom + 4
        const parentsBottom = Math.max(...ps.map(p => p.bottom))
        const midY = (parentsBottom + Math.min(...cs.map(c => c.top))) / 2
        parts.push(`M${sx} ${sy}V${midY}`)
        const xs = [sx, ...cs.map(c => c.x)]
        parts.push(`M${Math.min(...xs)} ${midY}H${Math.max(...xs)}`)
        cs.forEach(c => parts.push(`M${c.x} ${midY}V${c.top - 4}`))
      })
      setD(parts.join(''))
    }
    draw()
    const ro = new ResizeObserver(draw)
    ro.observe(el)
    document.fonts?.ready.then(draw)
    return () => ro.disconnect()
  }, [people])

  return <div className="ftree" ref={wrap}>
    <svg className="ftree-lines" aria-hidden="true"><path d={d}/></svg>
    {gens.map(g => <div className="ftree-row" key={g}>
      {row(g).map(p => <button key={p.id} className="ftree-node" data-node={p.id} onClick={() => onOpen(p)} aria-label={`${p.name}, ${p.relation}. ${p.next}. Open record`}>
        <span className={`tree-avatar ${statusClass[p.status]}`} data-avatar={p.id}>{initials(p.name)}<i/>{p.id === caregiverId && <em className="caregiver-badge" title="Main caregiver"><HeartPulse size={10}/></em>}</span>
        <b>{p.name.split(' ')[0]}{p.id === caregiverId ? ' (you)' : ''}</b>
        <span className="ftree-rel">{p.id === caregiverId ? 'Main caregiver' : shortRelation(p.relation)}</span>
        <small>{p.next}</small>
      </button>)}
    </div>)}
  </div>
}
