import { Landmark, LoaderCircle, Send } from 'lucide-react'

import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { maskAccountNumber } from '@/lib/format'
import type { BankAccount } from '@/types/api'

type PayoutFormProps = {
  selectedBankAccount: BankAccount | null
  amountRupees: string
  onAmountChange: (value: string) => void
  onSubmit: () => void
  isSubmitting: boolean
  formError: string | null
  successMessage: string | null
  canSubmit: boolean
}

export function PayoutForm({
  selectedBankAccount,
  amountRupees,
  onAmountChange,
  onSubmit,
  isSubmitting,
  formError,
  successMessage,
  canSubmit,
}: PayoutFormProps) {
  return (
    <Card className="border border-border/70 bg-card/90 shadow-sm">
      <CardHeader>
        <CardTitle>Request payout</CardTitle>
      </CardHeader>
      <CardContent className="space-y-5">
        <div className="space-y-2">
          <Label htmlFor="amount">Amount (INR)</Label>
          <Input
            id="amount"
            type="number"
            min="0"
            step="0.01"
            value={amountRupees}
            onChange={(event) => onAmountChange(event.target.value)}
            placeholder="Enter payout amount"
            className="h-11 rounded-xl"
            disabled={isSubmitting}
          />
        </div>

        <div className="rounded-2xl border border-dashed border-border bg-muted/30 p-4">
          <div className="mb-3 flex items-center gap-2 text-sm font-medium text-foreground">
            <Landmark className="size-4" />
            Selected destination account
          </div>

          {selectedBankAccount ? (
            <div className="space-y-1 text-sm text-muted-foreground">
              <p className="font-medium text-foreground">{selectedBankAccount.account_holder_name}</p>
              <p>
                {selectedBankAccount.bank_name} • {maskAccountNumber(selectedBankAccount.account_number)}
              </p>
              <p>IFSC: {selectedBankAccount.ifsc_code}</p>
            </div>
          ) : (
            <Alert>
              <AlertTitle>No bank account available</AlertTitle>
              <AlertDescription>
                Select a merchant with an active bank account to enable payout creation.
              </AlertDescription>
            </Alert>
          )}
        </div>

        {formError ? (
          <Alert variant="destructive">
            <AlertTitle>Payout request failed</AlertTitle>
            <AlertDescription>{formError}</AlertDescription>
          </Alert>
        ) : null}

        {successMessage ? (
          <Alert>
            <AlertTitle>Payout created</AlertTitle>
            <AlertDescription>{successMessage}</AlertDescription>
          </Alert>
        ) : null}

        <Button className="h-11 w-full rounded-xl" disabled={!canSubmit || isSubmitting} onClick={onSubmit}>
          {isSubmitting ? <LoaderCircle className="size-4 animate-spin" /> : <Send className="size-4" />}
          {isSubmitting ? 'Submitting...' : 'Submit payout request'}
        </Button>
      </CardContent>
    </Card>
  )
}
