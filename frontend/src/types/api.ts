export type MerchantSummary = {
  id: number
  name: string
  email: string
  is_active: boolean
}

export type BankAccount = {
  id: number
  account_holder_name: string
  bank_name: string
  account_number: string
  ifsc_code: string
}

export type MerchantWithBankAccounts = MerchantSummary & {
  bank_accounts: BankAccount[]
}

export type MerchantsResponse = {
  count: number
  results: MerchantWithBankAccounts[]
}

export type BalanceSummary = {
  merchant_id: number
  total_credits: number
  total_debits: number
  held_balance: number
  available_balance: number
}

export type LedgerEntry = {
  id: number
  entry_type: 'credit' | 'hold' | 'debit' | 'release'
  amount_paise: number
  payout_id: number | null
  created_at: string
}

export type MerchantBalanceResponse = {
  merchant: MerchantSummary
  balances: BalanceSummary
  recent_ledger_entries: LedgerEntry[]
}

export type PayoutStatus = 'pending' | 'processing' | 'completed' | 'failed'

export type Payout = {
  id: number
  merchant_id: number
  amount_paise: number
  status: PayoutStatus
  attempts_count: number
  bank_account: BankAccount
  created_at: string
  updated_at: string
}

export type MerchantPayoutsResponse = {
  merchant: MerchantSummary
  count: number
  results: Payout[]
}

export type PayoutCreateResponse = {
  id: number
  merchant_id: number
  bank_account_id: number
  amount_paise: number
  status: PayoutStatus
  attempts_count: number
  created_at: string
  updated_at: string
}
