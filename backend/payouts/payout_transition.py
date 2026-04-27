from django.utils import timezone

from payouts.models import Payout, PayoutStatus


class InvalidPayoutStateTransition(Exception):
    """Raised when code attempts an illegal payout status transition."""


ALLOWED_PAYOUT_TRANSITIONS = {
    PayoutStatus.PENDING: {PayoutStatus.PROCESSING},
    PayoutStatus.PROCESSING: {PayoutStatus.COMPLETED, PayoutStatus.FAILED},
    PayoutStatus.COMPLETED: set(),
    PayoutStatus.FAILED: set(),
}


def transition_payout_status(payout: Payout, to_status: str, failure_reason: str = "") -> Payout:
    if to_status not in ALLOWED_PAYOUT_TRANSITIONS.get(payout.status, set()):
        raise InvalidPayoutStateTransition(
            f"Illegal payout status transition from '{payout.status}' to '{to_status}'."
        )

    now = timezone.now()
    update_fields = ["status"]
    payout.status = to_status

    if to_status == PayoutStatus.PROCESSING:
        payout.processing_started_at = now
        payout.last_attempt_at = now
        update_fields.extend(["processing_started_at", "last_attempt_at"])

    elif to_status == PayoutStatus.COMPLETED:
        payout.completed_at = now
        update_fields.append("completed_at")

    elif to_status == PayoutStatus.FAILED:
        payout.failure_reason = failure_reason
        update_fields.append("failure_reason")

    payout.save(update_fields=update_fields)
    return payout
