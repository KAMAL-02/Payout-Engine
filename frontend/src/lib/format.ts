export function formatCurrencyFromPaise(amountPaise: number): string {
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
    minimumFractionDigits: 2,
  }).format(amountPaise / 100)
}

export function formatDateTime(value: string): string {
  return new Intl.DateTimeFormat('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

export function maskAccountNumber(accountNumber: string): string {
  if (accountNumber.length <= 4) {
    return accountNumber
  }

  return `••••${accountNumber.slice(-4)}`
}

export function toPaiseFromRupees(value: string): number | null {
  if (!value.trim()) {
    return null
  }

  const parsedValue = Number(value)
  if (Number.isNaN(parsedValue) || parsedValue <= 0) {
    return null
  }

  return Math.round(parsedValue * 100)
}
