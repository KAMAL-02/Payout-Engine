from celery import shared_task

from payouts.services import get_pending_payout_ids, process_payout_by_id


@shared_task
def process_payout_task(payout_id: int) -> dict:
    return process_payout_by_id(payout_id)


@shared_task
def dispatch_pending_payouts_task(limit: int = 100) -> dict:
    payout_ids = get_pending_payout_ids(limit=limit)
    for payout_id in payout_ids:
        process_payout_task.delay(payout_id)

    return {
        "dispatched_count": len(payout_ids),
        "payout_ids": payout_ids,
    }


@shared_task
def add_numbers(a: int, b: int) -> int:
    return a + b
