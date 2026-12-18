import { Building2, Plane, ShieldCheck, Stethoscope, UsersRound } from 'lucide-react'
import type { Panel } from '@/api/client'

const ICONS = { family: UsersRound, clinic: Stethoscope, employer: Building2, agency: Plane, admin: ShieldCheck } as const

export function PanelIcon({ panel, size = 20 }: { panel: Panel; size?: number }) {
  const Icon = ICONS[panel]
  return <Icon size={size} aria-hidden="true"/>
}
