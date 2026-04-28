import axios from 'axios'
import { AlertCircle, WalletCards } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { v4 as uuidv4 } from 'uuid'

import { createPayout, fetchMerchantBalance, fetchMerchantPayouts, fetchMerchants } from '@/api/payouts'
import { BalanceCard } from '@/components/dashboard/BalanceCard'
import { DashboardSkeleton } from '@/components/dashboard/DashboardSkeleton'
import { LedgerEntriesTable } from '@/components/dashboard/LedgerEntriesTable'
import { MerchantSelector } from '@/components/dashboard/MerchantSelector'
import { PayoutForm } from '@/components/dashboard/PayoutForm'
import { PayoutHistoryTable } from '@/components/dashboard/PayoutHistoryTable'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { formatCurrencyFromPaise, toPaiseFromRupees } from '@/lib/format'
import type {
  BankAccount,
  MerchantBalanceResponse,
  MerchantPayoutsResponse,
  MerchantWithBankAccounts,
} from '@/types/api'

function App() {
  const [merchants, setMerchants] = useState<MerchantWithBankAccounts[]>([])
  const [selectedMerchantId, setSelectedMerchantId] = useState<number | null>(null)
  const [selectedBankAccountId, setSelectedBankAccountId] = useState<number | null>(null)
  const [balanceData, setBalanceData] = useState<MerchantBalanceResponse | null>(null)
  const [payoutsData, setPayoutsData] = useState<MerchantPayoutsResponse | null>(null)
  const [amountRupees, setAmountRupees] = useState('')
  const [isBootstrapping, setIsBootstrapping] = useState(true)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [formError, setFormError] = useState<string | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  const selectedMerchant = useMemo(
    () => merchants.find((merchant) => merchant.id === selectedMerchantId) ?? null,
    [merchants, selectedMerchantId],
  )

  const selectedBankAccount = useMemo<BankAccount | null>(() => {
    if (!selectedMerchant) {
      return null
    }

    return selectedMerchant.bank_accounts.find((bankAccount) => bankAccount.id === selectedBankAccountId) ?? null
  }, [selectedBankAccountId, selectedMerchant])

  const amountPaise = useMemo(() => toPaiseFromRupees(amountRupees), [amountRupees])

  async function loadDashboardData(merchantId: number) {
    setErrorMessage(null)

    try {
      const [balanceResponse, payoutsResponse] = await Promise.all([
        fetchMerchantBalance(merchantId),
        fetchMerchantPayouts(merchantId),
      ])

      setBalanceData(balanceResponse)
      setPayoutsData(payoutsResponse)
    } catch {
      setErrorMessage('Unable to load merchant balances and payouts. Please ensure the backend is running.')
    }
  }

  useEffect(() => {
    async function bootstrapDashboard() {
      setIsBootstrapping(true)
      setErrorMessage(null)

      try {
        const merchantsResponse = await fetchMerchants()
        const availableMerchants = merchantsResponse.results
        setMerchants(availableMerchants)

        if (availableMerchants.length === 0) {
          setSelectedMerchantId(null)
          setSelectedBankAccountId(null)
          setBalanceData(null)
          setPayoutsData(null)
          return
        }

        const initialMerchant = availableMerchants[0]
        const initialBankAccount = initialMerchant.bank_accounts[0] ?? null

        setSelectedMerchantId(initialMerchant.id)
        setSelectedBankAccountId(initialBankAccount?.id ?? null)

        await loadDashboardData(initialMerchant.id)
      } catch {
        setErrorMessage('Unable to load merchants. Please ensure the backend is running and seeded.')
      } finally {
        setIsBootstrapping(false)
      }
    }

    void bootstrapDashboard()
  }, [])

  useEffect(() => {
    if (!selectedMerchant || selectedMerchant.bank_accounts.length === 0) {
      setSelectedBankAccountId(null)
      return
    }

    const bankAccountStillValid = selectedMerchant.bank_accounts.some(
      (bankAccount) => bankAccount.id === selectedBankAccountId,
    )

    if (!bankAccountStillValid) {
      setSelectedBankAccountId(selectedMerchant.bank_accounts[0].id)
    }
  }, [selectedBankAccountId, selectedMerchant])

  useEffect(() => {
    if (selectedMerchantId === null) {
      return
    }

    const balanceMatchesSelectedMerchant = balanceData?.merchant.id === selectedMerchantId
    const payoutsMatchSelectedMerchant = payoutsData?.merchant.id === selectedMerchantId

    if (balanceMatchesSelectedMerchant && payoutsMatchSelectedMerchant) {
      return
    }

    void loadDashboardData(selectedMerchantId)
  }, [balanceData?.merchant.id, payoutsData?.merchant.id, selectedMerchantId])

  useEffect(() => {
    if (selectedMerchantId === null) {
      return
    }

    const intervalId = window.setInterval(() => {
      void loadDashboardData(selectedMerchantId)
    }, 5000)

    return () => window.clearInterval(intervalId)
  }, [selectedMerchantId])

  function handleMerchantChange(merchantId: number) {
    setSelectedMerchantId(merchantId)

    const merchant = merchants.find((item) => item.id === merchantId) ?? null
    setSelectedBankAccountId(merchant?.bank_accounts[0]?.id ?? null)
    setBalanceData(null)
    setPayoutsData(null)
    setFormError(null)
    setSuccessMessage(null)
    setAmountRupees('')
  }

  async function handleSubmitPayout() {
    setFormError(null)
    setSuccessMessage(null)

    if (selectedMerchantId === null) {
      setFormError('Please select a merchant.')
      return
    }

    if (!selectedBankAccountId) {
      setFormError('Please select a bank account.')
      return
    }

    if (!amountPaise || amountPaise <= 0) {
      setFormError('Please enter a valid positive payout amount.')
      return
    }

    if (balanceData && amountPaise > balanceData.balances.available_balance) {
      setFormError('Requested payout amount exceeds the available balance.')
      return
    }

    setIsSubmitting(true)

    try {
      const response = await createPayout({
        merchantId: selectedMerchantId,
        bankAccountId: selectedBankAccountId,
        amountPaise,
        idempotencyKey: uuidv4(),
      })

      setSuccessMessage(
        `Payout #${response.id} created successfully for ${formatCurrencyFromPaise(response.amount_paise)}.`,
      )
      setAmountRupees('')
      await loadDashboardData(selectedMerchantId)
    } catch (error) {
      if (axios.isAxiosError(error)) {
        const detail = error.response?.data?.detail
        if (typeof detail === 'string') {
          setFormError(detail)
        } else {
          setFormError('Unable to create payout. Please try again.')
        }
      } else {
        setFormError('Unable to create payout. Please try again.')
      }
    } finally {
      setIsSubmitting(false)
    }
  }

  const hasDashboardData = balanceData !== null && payoutsData !== null
  const canSubmitPayout = Boolean(selectedMerchantId && selectedBankAccountId && amountPaise && amountPaise > 0)

  return (
    <main className="min-h-screen bg-[radial-gradient(circle_at_top,_rgba(59,130,246,0.10),_transparent_40%),linear-gradient(to_bottom,_rgba(255,255,255,1),_rgba(248,250,252,1))] px-4 py-8 sm:px-6 lg:px-8">
      <div className="mx-auto max-w-7xl space-y-6">
        <section className="space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full border border-border bg-background/80 px-3 py-1.5 text-xs font-medium text-muted-foreground shadow-sm backdrop-blur">
            <WalletCards className="size-3.5" />
            Payout engine
          </div>

          <MerchantSelector
            merchants={merchants}
            selectedMerchantId={selectedMerchantId}
            selectedBankAccountId={selectedBankAccountId}
            onMerchantChange={handleMerchantChange}
            onBankAccountChange={setSelectedBankAccountId}
          />
        </section>

        {errorMessage ? (
          <Alert variant="destructive">
            <AlertCircle className="size-4" />
            <AlertTitle>Dashboard data unavailable</AlertTitle>
            <AlertDescription>{errorMessage}</AlertDescription>
          </Alert>
        ) : null}

        {isBootstrapping || !hasDashboardData ? (
          <DashboardSkeleton />
        ) : (
          <>
            <section className="grid gap-4 sm:grid-cols-2 xl:max-w-2xl">
              <BalanceCard
                title="Available balance"
                amountPaise={balanceData.balances.available_balance}
                icon="wallet"
              />
              <BalanceCard
                title="Held balance"
                amountPaise={balanceData.balances.held_balance}
                icon="hold"
              />
            </section>

            <section className="grid gap-6 xl:grid-cols-[minmax(0,380px)_minmax(0,1fr)]">
              <PayoutForm
                selectedBankAccount={selectedBankAccount}
                amountRupees={amountRupees}
                onAmountChange={setAmountRupees}
                onSubmit={handleSubmitPayout}
                isSubmitting={isSubmitting}
                formError={formError}
                successMessage={successMessage}
                canSubmit={canSubmitPayout}
              />
              <PayoutHistoryTable payouts={payoutsData.results} />
            </section>

            <section>
              <LedgerEntriesTable ledgerEntries={balanceData.recent_ledger_entries} />
            </section>
          </>
        )}
      </div>
    </main>
  )
}

export default App
