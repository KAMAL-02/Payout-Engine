import { Badge } from '@/components/ui/badge'
import type { PayoutStatus } from '@/types/api'

type StatusBadgeProps = {
  status: PayoutStatus
}

const statusConfig: Record<PayoutStatus, { label: string; className: string }> = {
  pending: {
    label: 'Pending',
    className: 'border-amber-200 bg-amber-50 text-amber-700',
  },
  processing: {
    label: 'Processing',
    className: 'border-sky-200 bg-sky-50 text-sky-700',
  },
  completed: {
    label: 'Completed',
    className: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  },
  failed: {
    label: 'Failed',
    className: 'border-rose-200 bg-rose-50 text-rose-700',
  },
}

export function StatusBadge({ status }: StatusBadgeProps) {
  const config = statusConfig[status]

  return (
    <Badge variant="outline" className={config.className}>
      {config.label}
    </Badge>
  )
}
