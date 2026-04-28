import { Clock3 } from 'lucide-react'

import { StatusBadge } from '@/components/dashboard/StatusBadge'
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
import { formatCurrencyFromPaise, formatDateTime, maskAccountNumber } from '@/lib/format'
import type { Payout } from '@/types/api'

type PayoutHistoryTableProps = {
  payouts: Payout[]
}

export function PayoutHistoryTable({ payouts }: PayoutHistoryTableProps) {
  return (
    <Card className="border border-border/70 bg-card/90 shadow-sm">
      <CardHeader>
        <CardTitle>Payout history</CardTitle>
      </CardHeader>
      <CardContent>
        <ScrollArea className="h-[420px] pr-4">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Payout</TableHead>
                <TableHead>Bank</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Amount</TableHead>
                <TableHead>Created</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {payouts.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={5} className="py-12 text-center text-muted-foreground">
                    <div className="flex flex-col items-center gap-2">
                      <Clock3 className="size-5" />
                      <p>No payouts found for this merchant yet.</p>
                    </div>
                  </TableCell>
                </TableRow>
              ) : (
                payouts.map((payout) => (
                  <TableRow key={payout.id}>
                    <TableCell className="font-medium">#{payout.id}</TableCell>
                    <TableCell>
                      <div className="space-y-0.5">
                        <p>{payout.bank_account.bank_name}</p>
                        <p className="text-xs text-muted-foreground">
                          {maskAccountNumber(payout.bank_account.account_number)}
                        </p>
                      </div>
                    </TableCell>
                    <TableCell>
                      <StatusBadge status={payout.status} />
                    </TableCell>
                    <TableCell className="text-right font-medium">
                      {formatCurrencyFromPaise(payout.amount_paise)}
                    </TableCell>
                    <TableCell className="text-muted-foreground">
                      {formatDateTime(payout.created_at)}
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
