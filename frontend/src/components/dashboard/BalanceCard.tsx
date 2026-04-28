import { ArrowDownRight, ArrowUpRight, HandCoins, Wallet } from 'lucide-react'
import type { ReactNode } from 'react'

import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { formatCurrencyFromPaise } from '@/lib/format'

type BalanceCardProps = {
  title: string
  amountPaise: number
  icon: 'wallet' | 'hold' | 'credit' | 'debit'
}

const iconMap: Record<BalanceCardProps['icon'], ReactNode> = {
  wallet: <Wallet className="size-4 text-emerald-600" />,
  hold: <HandCoins className="size-4 text-amber-600" />,
  credit: <ArrowDownRight className="size-4 text-sky-600" />,
  debit: <ArrowUpRight className="size-4 text-rose-600" />,
}

export function BalanceCard({ title, amountPaise, icon }: BalanceCardProps) {
  return (
    <Card className="border border-border/70 bg-card/90 shadow-sm">
      <CardHeader className="flex flex-row items-start justify-between gap-3 space-y-0">
        <div>
          <p className="text-sm text-muted-foreground">{title}</p>
          <CardTitle className="mt-2 text-2xl font-semibold tracking-tight">
            {formatCurrencyFromPaise(amountPaise)}
          </CardTitle>
        </div>
        <div className="rounded-full bg-muted p-2">{iconMap[icon]}</div>
      </CardHeader>
      <CardContent className="pt-0" />
    </Card>
  )
}
