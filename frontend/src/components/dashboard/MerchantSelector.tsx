import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { maskAccountNumber } from '@/lib/format'
import type { BankAccount, MerchantWithBankAccounts } from '@/types/api'

type MerchantSelectorProps = {
  merchants: MerchantWithBankAccounts[]
  selectedMerchantId: number | null
  selectedBankAccountId: number | null
  onMerchantChange: (merchantId: number) => void
  onBankAccountChange: (bankAccountId: number) => void
}

export function MerchantSelector({
  merchants,
  selectedMerchantId,
  selectedBankAccountId,
  onMerchantChange,
  onBankAccountChange,
}: MerchantSelectorProps) {
  const selectedMerchant = merchants.find((merchant) => merchant.id === selectedMerchantId) ?? null
  const availableBankAccounts: BankAccount[] = selectedMerchant?.bank_accounts ?? []

  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:flex-wrap sm:items-end">
      <div className="w-full space-y-2 sm:w-[220px]">
        <p className="text-sm font-medium text-foreground">Merchant</p>
        <Select
          value={selectedMerchantId ? String(selectedMerchantId) : undefined}
          onValueChange={(value) => onMerchantChange(Number(value))}
        >
          <SelectTrigger className="h-10 w-full rounded-xl bg-background">
            <SelectValue placeholder="Select merchant" />
          </SelectTrigger>
          <SelectContent>
            {merchants.map((merchant) => (
              <SelectItem key={merchant.id} value={String(merchant.id)}>
                {merchant.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>

      <div className="w-full space-y-2 sm:w-[280px]">
        <p className="text-sm font-medium text-foreground">Bank account</p>
        <Select
          value={selectedBankAccountId ? String(selectedBankAccountId) : undefined}
          onValueChange={(value) => onBankAccountChange(Number(value))}
          disabled={availableBankAccounts.length === 0}
        >
          <SelectTrigger className="h-10 w-full rounded-xl bg-background">
            <SelectValue placeholder="Select bank account" />
          </SelectTrigger>
          <SelectContent>
            {availableBankAccounts.map((bankAccount) => (
              <SelectItem key={bankAccount.id} value={String(bankAccount.id)}>
                {bankAccount.bank_name} {maskAccountNumber(bankAccount.account_number)}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
    </div>
  )
}
