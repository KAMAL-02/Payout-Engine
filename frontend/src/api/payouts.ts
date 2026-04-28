import { apiClient } from '@/api/client'
import type {
  MerchantBalanceResponse,
  MerchantPayoutsResponse,
  MerchantsResponse,
  PayoutCreateResponse,
} from '@/types/api'

export async function fetchMerchants() {
  const response = await apiClient.get<MerchantsResponse>('/merchants/')
  return response.data
}

export async function fetchMerchantBalance(merchantId: number) {
  const response = await apiClient.get<MerchantBalanceResponse>(`/merchants/${merchantId}/balance/`)
  return response.data
}

export async function fetchMerchantPayouts(merchantId: number) {
  const response = await apiClient.get<MerchantPayoutsResponse>(`/merchants/${merchantId}/payouts/`)
  return response.data
}

export async function createPayout(params: {
  merchantId: number
  bankAccountId: number
  amountPaise: number
  idempotencyKey: string
}) {
  const response = await apiClient.post<PayoutCreateResponse>(
    '/payouts',
    {
      merchant_id: params.merchantId,
      bank_account_id: params.bankAccountId,
      amount_paise: params.amountPaise,
    },
    {
      headers: {
        'Idempotency-Key': params.idempotencyKey,
      },
    },
  )

  return response.data
}
