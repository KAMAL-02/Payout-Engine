import hashlib
import json
import random
from datetime import timedelta
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone

from payouts.models import (
    BankAccount,
    IdempotencyRequest,
    IdempotencyRequestStatus,
    LedgerEntry,
    LedgerEntryType,
    Merchant,
    Payout,
    PayoutStatus,
)
from payouts.payout_transition import transition_payout_status


PROCESSING_STUCK_SECONDS = 30
MAX_PAYOUT_ATTEMPTS = 3
RETRY_BASE_SECONDS = 30


def _calculate_retry_delay_seconds(attempts_count: int) -> int:
    safe_attempt_number = max(attempts_count, 1)
    return RETRY_BASE_SECONDS * (2 ** (safe_attempt_number - 1))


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


def build_payout_request_hash(amount_paise: int, bank_account_id: int) -> str:
    payload = {
        "amount_paise": amount_paise,
        "bank_account_id": bank_account_id,
    }
    normalized_payload = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(normalized_payload.encode("utf-8")).hexdigest()


def get_idempotency_expiry():
    return timezone.now() + timedelta(hours=24)


# underscore at beginning to indicate this function is for internal use
def _evaluate_existing_idempotency_request(
    idempotency_request: IdempotencyRequest,
    request_hash: str,
) -> dict:
    if idempotency_request.request_hash and idempotency_request.request_hash != request_hash:
        return {
            "state": "conflict",
            "record": idempotency_request,
            "message": "Idempotency key already used with a different request payload.",
        }

    if idempotency_request.status == IdempotencyRequestStatus.COMPLETED:
        return {
            "state": "completed",
            "record": idempotency_request,
            "response_status_code": idempotency_request.response_status_code,
            "response_body": idempotency_request.response_body,
            "payout_id": idempotency_request.payout_id,
        }

    return {
        "state": "in_progress",
        "record": idempotency_request,
        "message": "A request with this idempotency key is already in progress.",
    }


@transaction.atomic
def prepare_idempotency_request(
    merchant: Merchant,
    key: UUID,
    amount_paise: int,
    bank_account_id: int,
) -> dict:
    request_hash = build_payout_request_hash(
        amount_paise=amount_paise,
        bank_account_id=bank_account_id,
    )
    now = timezone.now()

    existing_request = IdempotencyRequest.objects.select_for_update().filter(
        merchant=merchant,
        key=key,
    ).first()

    if existing_request:
        if existing_request.expires_at <= now:
            existing_request.request_hash = request_hash
            existing_request.status = IdempotencyRequestStatus.IN_PROGRESS
            existing_request.response_status_code = None
            existing_request.response_body = None
            existing_request.payout = None
            existing_request.expires_at = get_idempotency_expiry()
            existing_request.save(
                update_fields=[
                    "request_hash",
                    "status",
                    "response_status_code",
                    "response_body",
                    "payout",
                    "expires_at",
                    "updated_at",
                ]
            )
            return {
                "state": "new",
                "record": existing_request,
                "request_hash": request_hash,
            }

        return _evaluate_existing_idempotency_request(existing_request, request_hash)

    try:
        idempotency_request = IdempotencyRequest.objects.create(
            merchant=merchant,
            key=key,
            request_hash=request_hash,
            status=IdempotencyRequestStatus.IN_PROGRESS,
            expires_at=get_idempotency_expiry(),
        )
    except IntegrityError:
        existing_request = IdempotencyRequest.objects.select_for_update().get(
            merchant=merchant,
            key=key,
        )
        if existing_request.expires_at <= now:
            existing_request.request_hash = request_hash
            existing_request.status = IdempotencyRequestStatus.IN_PROGRESS
            existing_request.response_status_code = None
            existing_request.response_body = None
            existing_request.payout = None
            existing_request.expires_at = get_idempotency_expiry()
            existing_request.save(
                update_fields=[
                    "request_hash",
                    "status",
                    "response_status_code",
                    "response_body",
                    "payout",
                    "expires_at",
                    "updated_at",
                ]
            )
            return {
                "state": "new",
                "record": existing_request,
                "request_hash": request_hash,
            }
        return _evaluate_existing_idempotency_request(existing_request, request_hash)

    return {
        "state": "new",
        "record": idempotency_request,
        "request_hash": request_hash,
    }


@transaction.atomic
def complete_idempotency_request(
    idempotency_request: IdempotencyRequest,
    response_status_code: int,
    response_body: dict,
    payout: Payout | None = None,
) -> IdempotencyRequest:
    idempotency_request.status = IdempotencyRequestStatus.COMPLETED
    idempotency_request.response_status_code = response_status_code
    idempotency_request.response_body = response_body
    idempotency_request.payout = payout
    idempotency_request.save(
        update_fields=[
            "status",
            "response_status_code",
            "response_body",
            "payout",
            "updated_at",
        ]
    )
    return idempotency_request


def _build_error_response_body(detail: str) -> dict:
    return {"detail": detail}



def _build_payout_response_body(payout: Payout) -> dict:
    return {
        "id": payout.id,
        "merchant_id": payout.merchant_id,
        "bank_account_id": payout.bank_account_id,
        "amount_paise": payout.amount_paise,
        "status": payout.status,
        "attempts_count": payout.attempts_count,
        "created_at": payout.created_at.isoformat(),
        "updated_at": payout.updated_at.isoformat(),
    }


def simulate_payout_outcome() -> str:
    roll = random.randint(1, 100)
    if roll <= 70:
        return PayoutStatus.COMPLETED
    if roll <= 90:
        return PayoutStatus.FAILED
    return "hanging"


def get_pending_payout_ids(limit: int = 100) -> list[int]:
    return list(
        Payout.objects.filter(status=PayoutStatus.PENDING)
        .order_by("created_at")
        .values_list("id", flat=True)[:limit]
    )


def get_retryable_processing_payout_ids(limit: int = 100) -> list[int]:
    now = timezone.now()
    stuck_threshold = now - timedelta(seconds=PROCESSING_STUCK_SECONDS)
    return list(
        Payout.objects.filter(status=PayoutStatus.PROCESSING)
        .filter(
            Q(next_retry_at__isnull=False, next_retry_at__lte=now)
            | Q(next_retry_at__isnull=True, processing_started_at__lte=stuck_threshold)
        )
        .order_by("last_attempt_at", "created_at")
        .values_list("id", flat=True)[:limit]
    )


def payout_processing_on_commit(payout_id: int) -> None:
    from payouts.tasks import process_payout_task

    transaction.on_commit(lambda: process_payout_task.delay(payout_id))


@transaction.atomic
def finalize_completed_payout(payout: Payout) -> Payout:
    LedgerEntry.objects.create(
        merchant=payout.merchant,
        payout=payout,
        entry_type=LedgerEntryType.DEBIT,
        amount_paise=payout.amount_paise,
    )
    transition_payout_status(payout, PayoutStatus.COMPLETED)
    payout.refresh_from_db()
    return payout


@transaction.atomic
def finalize_failed_payout(payout: Payout, failure_reason: str = "Simulated settlement failure.") -> Payout:
    LedgerEntry.objects.create(
        merchant=payout.merchant,
        payout=payout,
        entry_type=LedgerEntryType.RELEASE,
        amount_paise=payout.amount_paise,
    )
    transition_payout_status(payout, PayoutStatus.FAILED, failure_reason=failure_reason)
    payout.refresh_from_db()
    return payout


@transaction.atomic
def process_payout_by_id(payout_id: int) -> dict:
    payout = (
        Payout.objects.select_for_update()
        .select_related("merchant", "bank_account")
        .filter(pk=payout_id)
        .first()
    )

    if not payout:
        return {
            "state": "not_found",
            "detail": f"Payout with id {payout_id} was not found.",
        }

    if payout.status == PayoutStatus.COMPLETED:
        return {
            "state": "already_completed",
            "payout_id": payout.id,
            "status": payout.status,
        }

    if payout.status == PayoutStatus.FAILED:
        return {
            "state": "already_failed",
            "payout_id": payout.id,
            "status": payout.status,
        }

    now = timezone.now()

    if payout.status == PayoutStatus.PROCESSING:
        retry_due = False
        if payout.next_retry_at:
            retry_due = payout.next_retry_at <= now
        elif payout.processing_started_at:
            retry_due = payout.processing_started_at <= now - timedelta(seconds=PROCESSING_STUCK_SECONDS)

        if not retry_due:
            return {
                "state": "already_processing",
                "payout_id": payout.id,
                "status": payout.status,
                "attempts_count": payout.attempts_count,
                "next_retry_at": payout.next_retry_at.isoformat() if payout.next_retry_at else None,
            }

    if payout.status == PayoutStatus.PENDING:
        payout.attempts_count = 1
        payout.last_attempt_at = now
        payout.next_retry_at = None
        payout.save(update_fields=["attempts_count", "last_attempt_at", "next_retry_at", "updated_at"])
        transition_payout_status(payout, PayoutStatus.PROCESSING)
        payout.refresh_from_db()

    elif payout.status == PayoutStatus.PROCESSING:
        if payout.attempts_count >= MAX_PAYOUT_ATTEMPTS:
            payout = finalize_failed_payout(
                payout,
                failure_reason="Payout failed after maximum retry attempts.",
            )
            return {
                "state": "max_attempts_reached",
                "payout_id": payout.id,
                "status": payout.status,
                "attempts_count": payout.attempts_count,
            }

        payout.attempts_count += 1
        payout.last_attempt_at = now
        payout.next_retry_at = None
        payout.save(update_fields=["attempts_count", "last_attempt_at", "next_retry_at", "updated_at"])

    outcome = simulate_payout_outcome()

    if outcome == "hanging":
        retry_delay_seconds = _calculate_retry_delay_seconds(payout.attempts_count)
        payout.next_retry_at = now + timedelta(seconds=retry_delay_seconds)
        payout.save(update_fields=["next_retry_at", "updated_at"])
        return {
            "state": "hanging",
            "payout_id": payout.id,
            "status": payout.status,
            "attempts_count": payout.attempts_count,
            "next_retry_at": payout.next_retry_at.isoformat(),
            "retry_delay_seconds": retry_delay_seconds,
        }

    if outcome == PayoutStatus.COMPLETED:
        payout = finalize_completed_payout(payout)
        return {
            "state": "processed",
            "payout_id": payout.id,
            "status": payout.status,
            "attempts_count": payout.attempts_count,
        }

    payout = finalize_failed_payout(payout)
    return {
        "state": "processed",
        "payout_id": payout.id,
        "status": payout.status,
        "attempts_count": payout.attempts_count,
    }


@transaction.atomic
def create_payout_request(
    merchant: Merchant,
    amount_paise: int,
    bank_account_id: int,
    idempotency_key: UUID,
) -> dict:
    idempotency_result = prepare_idempotency_request(
        merchant=merchant,
        key=idempotency_key,
        amount_paise=amount_paise,
        bank_account_id=bank_account_id,
    )

    if idempotency_result["state"] == "completed":
        return {
            "state": "completed",
            "status_code": idempotency_result["response_status_code"],
            "response_body": idempotency_result["response_body"],
            "payout_id": idempotency_result.get("payout_id"),
        }

    if idempotency_result["state"] == "in_progress":
        return {
            "state": "in_progress",
            "status_code": 409,
            "response_body": _build_error_response_body(idempotency_result["message"]),
        }

    if idempotency_result["state"] == "conflict":
        return {
            "state": "conflict",
            "status_code": 409,
            "response_body": _build_error_response_body(idempotency_result["message"]),
        }

    idempotency_request = idempotency_result["record"]

    if amount_paise <= 0:
        response_body = _build_error_response_body("Payout amount must be greater than zero.")
        complete_idempotency_request(
            idempotency_request=idempotency_request,
            response_status_code=400,
            response_body=response_body,
        )
        return {
            "state": "error",
            "status_code": 400,
            "response_body": response_body,
        }

    locked_merchant = Merchant.objects.select_for_update().get(pk=merchant.pk)

    bank_account = BankAccount.objects.filter(
        id=bank_account_id,
        merchant=locked_merchant,
        is_active=True,
    ).first()
    if not bank_account:
        response_body = _build_error_response_body(
            "Bank account not found for this merchant or inactive."
        )
        complete_idempotency_request(
            idempotency_request=idempotency_request,
            response_status_code=400,
            response_body=response_body,
        )
        return {
            "state": "error",
            "status_code": 400,
            "response_body": response_body,
        }

    balance_summary = get_merchant_balance_summary(locked_merchant.id)
    available_balance = balance_summary["available_balance"]
    if available_balance < amount_paise:
        response_body = _build_error_response_body("Insufficient available balance.")
        complete_idempotency_request(
            idempotency_request=idempotency_request,
            response_status_code=400,
            response_body=response_body,
        )
        return {
            "state": "error",
            "status_code": 400,
            "response_body": response_body,
        }

    payout = Payout.objects.create(
        merchant=locked_merchant,
        bank_account=bank_account,
        amount_paise=amount_paise,
        status=PayoutStatus.PENDING,
    )

    LedgerEntry.objects.create(
        merchant=locked_merchant,
        payout=payout,
        entry_type=LedgerEntryType.HOLD,
        amount_paise=amount_paise,
    )

    response_body = _build_payout_response_body(payout)
    complete_idempotency_request(
        idempotency_request=idempotency_request,
        response_status_code=201,
        response_body=response_body,
        payout=payout,
    )

    payout_processing_on_commit(payout.id)

    return {
        "state": "created",
        "status_code": 201,
        "response_body": response_body,
        "payout": payout,
    }
