from django.db.models import Q, Sum
from django.db.models.functions import Coalesce

from payouts.models import LedgerEntry, LedgerEntryType, PayoutStatus


def get_merchant_balance_summary(merchant_id: int) -> dict:
    ledger_totals = LedgerEntry.objects.filter(merchant_id=merchant_id).aggregate(
        total_credits=Coalesce(
            Sum(
                "amount_paise",
                filter=Q(entry_type=LedgerEntryType.CREDIT),
            ),
            0,
        ),
        total_debits=Coalesce(
            Sum(
                "amount_paise",
                filter=Q(entry_type=LedgerEntryType.DEBIT),
            ),
            0,
        ),
    )

    held_totals = LedgerEntry.objects.filter(
        merchant_id=merchant_id,
        entry_type=LedgerEntryType.HOLD,
        payout__status__in=[PayoutStatus.PENDING, PayoutStatus.PROCESSING],
    ).aggregate(
        held_balance=Coalesce(Sum("amount_paise"), 0),
    )

    total_credits = ledger_totals["total_credits"]
    total_debits = ledger_totals["total_debits"]
    held_balance = held_totals["held_balance"]
    available_balance = total_credits - total_debits - held_balance

    return {
        "merchant_id": merchant_id,
        "total_credits": total_credits,
        "total_debits": total_debits,
        "held_balance": held_balance,
        "available_balance": available_balance,
    }
