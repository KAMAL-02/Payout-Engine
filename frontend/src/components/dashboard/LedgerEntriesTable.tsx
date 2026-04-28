import { History } from 'lucide-react'

import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { formatCurrencyFromPaise, formatDateTime } from '@/lib/format'
import type { LedgerEntry } from '@/types/api'

type LedgerEntriesTableProps = {
  ledgerEntries: LedgerEntry[]
}

const ledgerTypeStyles: Record<LedgerEntry['entry_type'], string> = {
  credit: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  hold: 'border-amber-200 bg-amber-50 text-amber-700',
  debit: 'border-rose-200 bg-rose-50 text-rose-700',
  release: 'border-sky-200 bg-sky-50 text-sky-700',
}

export function LedgerEntriesTable({ ledgerEntries }: LedgerEntriesTableProps) {
  const activityEntries = ledgerEntries.filter(
    (entry) => entry.entry_type === 'credit' || entry.entry_type === 'debit',
  )

  return (
    <Card className="border border-border/70 bg-card/90 shadow-sm">
      <CardHeader>
        <CardTitle>Recent activity</CardTitle>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-[340px] pr-4">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Type</TableHead>
                <TableHead>Payout</TableHead>
                <TableHead className="text-right">Amount</TableHead>
                <TableHead>Created</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {activityEntries.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4} className="py-12 text-center text-muted-foreground">
                    <div className="flex flex-col items-center gap-2">
                      <History className="size-5" />
                      <p>No activity found for this merchant.</p>
                    </div>
                  </TableCell>
                </TableRow>
              ) : (
                activityEntries.map((entry) => (
                  <TableRow key={entry.id}>
                    <TableCell>
                      <Badge variant="outline" className={ledgerTypeStyles[entry.entry_type]}>
                        {entry.entry_type}
                      </Badge>
                    </TableCell>
                    <TableCell>{entry.payout_id ? `#${entry.payout_id}` : '—'}</TableCell>
                    <TableCell className="text-right font-medium">
                      {formatCurrencyFromPaise(entry.amount_paise)}
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {formatDateTime(entry.created_at)}
                    </TableCell>
                  </TableRow>
                ))
              )}
            </TableBody>
          </Table>
        </ScrollArea>
      </CardContent>
    </Card>
  )
}
