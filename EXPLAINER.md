## 1) The Ledger

### Balance calculation query

Code location: `backend/payouts/services.py:35-72`

```python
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

```

### Ledger modeling choice

Used append style ledger where instead of modifying any existing row we create new row for every money movement, the entry types are:

- `credit` — Money credited to the merchant
- `hold` — Money which is reserved for a pending payout, it shows that this amount is not yet debited but also not available for new payouts
- `debit` — Money movement when a payout completes successfully
- `release` — It represents those payout which got failed and thus the hold amount which was blocked for the payout is now released and available for new payouts

Why this model:

1. To record all the money movements that is happening in the system, instead of editing any particular row
2. This model doesnt let us be dependent on particular row like merchant.bank_account.balance to be the single source of truth since it can be edited by mistake, can cause inconsistencies, so we calculate the balance from the ledger entries which acts as the source of truth
3. This model also helps us track those payout which got failed via the status release
4. It maintains the balance calculation logic simple and consistent

---

## 2) The Lock

### Code preventing two concurrent payouts

Code location: `backend/payouts/services.py:416-533`

```python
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

    ...

    locked_merchant = Merchant.objects.select_for_update().get(pk=merchant.pk)

    bank_account = BankAccount.objects.filter(
        id=bank_account_id,
        merchant=locked_merchant,
        is_active=True,
    ).first()

    ...

    balance_summary = get_merchant_balance_summary(locked_merchant.id)
    available_balance = balance_summary["available_balance"]
    if available_balance < amount_paise:
        ...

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

    ...
```

### Database primitive used

The primitive used is the combination of two things: 

```python
select_for_update()
```

inside:

```python
@transaction.atomic
```
without the row level locking, both concurrent requests could read the same available balance and both could create payouts, both can think that money is available so i can use that money and create the payout which is technically wrong, since two request both of amount 60 rupees can create payout if the available balance is 100 rupees, which is not correct, the correct approach should be that only 1 request should be able to create the payout and other request should fail with insufficient balance 

so with the current implementation:

1. When the first request comes, we start a transaction and lock the merchant row with `select_for_update()`
2. the balance is calculated inside the transaction, so it sees the correct available balance and creates the payout and `hold` ledger entry
3. after the first transaction is commited, the second request which is waiting for the lock to be released, gets the lock and recalculates the balance
4. if funds are no longer enough, it returns `Insufficient available balance.`

thats how it prevents the race condition

### Why instead of locking the ledger_entries, the merchant account is locked

we are locking the merchant row because the balance is logically scoped to a merchant and all the payout, balance calculation, ledger entries and stuff are related to the merchant, so it makes more sense to lock the merchant row instead of locking the ledger entries, since ledger entries can grow over time and it can cause performance issues if we try to lock them

---

## 3) The Idempotency

### How system knows it has seen the key before

Code locations:
- `backend/payouts/services.py:75-81` → request hash generation
- `backend/payouts/services.py:89-113` → evaluation of an existing idempotency record
- `backend/payouts/services.py:116-203` → creation/locking of idempotency record
- `backend/payouts/models.py` → unique constraint on `(merchant, key)`

the system knows it has seen the key before by checking the idempotency table for the record with same merchant and same key since there is unique constraint on `(merchant, key)`, if it finds the records then it means it has seen the key before, if the status of idempotency record is `completed` then it returns the saved response and if status is `in_progress` then it returns the conflict response, if the record is expired then it allows to create new record for the new request

### Behavior when first request is in flight and second arrives

- The first request appears then we fetch the idempotency record for the merchant and key and we use `select_for_update()` to lock that record, since there is unique constraint on `(merchant, key)`, if another request with same merchant and key arrives while the first request is still in progress, it will try to fetch the same idempotency record and it will be locked by the first request, so the second request will wait for the lock to be released, when the first request finishes, it updates the idempotency record status to `completed` and saves the response, then when the second request gets the lock and checks the idempotency record, it sees that the status is `completed` and it returns the saved response instead of creating another payout

---

## 4) The State Machine

### Where `failed -> completed` is blocked

Code location: `backend/payouts/payout_transition.py:10-22`

```python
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
```
For `payoutStatus.FAILED: set()` there is no allowed transition, so any payout trying to transition from `failed` to any other status will raise an exception, and same goes for `completed` to any other status

---

## 5) The AI Audit

AI first gave a version where it tried to lock the merchant's ledger entries while creating payout. I changed that because locking ledger rows is not the right serialization point here. As ledger entries keep growing over time, locking all relevant `LedgerEntry` rows for a merchant during payout creation can become inefficient and is harder to reason about. The actual contention is on the merchant's available funds, so the better lock target is the merchant row.

### AI given code

```python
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

    ...

    LedgerEntry.objects.select_for_update().filter(merchant=merchant)

    balance_summary = get_merchant_balance_summary(merchant.id)
    available_balance = balance_summary["available_balance"]
    if available_balance < amount_paise:
        return {
            "status_code": 400,
            "response_body": {"detail": "Insufficient available balance."},
        }

    payout = Payout.objects.create(
        merchant=merchant,
        bank_account_id=bank_account_id,
        amount_paise=amount_paise,
        status=PayoutStatus.PENDING,
    )

    LedgerEntry.objects.create(
        merchant=merchant,
        payout=payout,
        entry_type=LedgerEntryType.HOLD,
        amount_paise=amount_paise,
    )

    return {
        "status_code": 201,
        "response_body": {"id": payout.id},
    }
```

### What I changed

I changed it to lock the merchant row instead of locking ledger entries.

### Current implementation

```python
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

    ...

    locked_merchant = Merchant.objects.select_for_update().get(pk=merchant.pk)

    bank_account = BankAccount.objects.filter(
        id=bank_account_id,
        merchant=locked_merchant,
        is_active=True,
    ).first()

    ...

    balance_summary = get_merchant_balance_summary(locked_merchant.id)
    available_balance = balance_summary["available_balance"]
    if available_balance < amount_paise:
        ...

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

    ...
```

