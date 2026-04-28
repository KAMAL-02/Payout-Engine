# Payout Engine

The system models the core money movement between merchant credits and outbound INR payouts, with a focus on:

- **ledger correctness**
- **integer money storage in paise**
- **idempotent payout creation**
- **concurrency-safe balance reservation**
- **background payout processing with retries**

---

## Tech Stack

### Backend
- **Django 5**
- **Django REST Framework**
- **PostgreSQL**
- **Celery**
- **Redis**

### Frontend
- **React**
- **TypeScript**
- **Tailwind CSS**

---

## Features Implemented

### Backend
- Merchant, bank account, payout, ledger, and idempotency models
- Balance calculation from ledger entries using **database aggregation**
- `POST /api/v1/payouts` with **Idempotency-Key** support
- Concurrency-safe payout reservation using **transactions + row locking**
- Payout state machine with legal transition validation
- Async payout processing using **Celery worker**
- Simulated settlement outcomes:
  - 70% success
  - 20% failure
  - 10% hanging in processing
- Retry flow for stuck payouts with exponential backoff
- Atomic release of held funds when a payout fails
- Seed data for demo merchants and credit history

### Frontend
- Merchant selector
- Bank account selector
- Balance summary cards
- Recent activity table
- Payout request form
- Payout history table
- Polling-based live payout status refresh

---

## System Design Summary

### Ledger model
All money is stored in **paise** as integers.

Ledger entry types:

- `credit` → inbound merchant funds
- `hold` → funds reserved for a payout request
- `debit` → successful payout settlement
- `release` → held funds returned on payout failure

### Balance rules
Displayed balance is derived from ledger data:

- `total_credits = sum(credit)`
- `total_debits = sum(debit)`
- `held_balance = sum(hold for payouts still pending/processing)`
- `available_balance = total_credits - total_debits - held_balance`

This ensures money movement is auditable and avoids storing a mutable balance field as the source of truth.

### Payout lifecycle
Allowed transitions:

- `pending -> processing -> completed`
- `pending -> processing -> failed`

Illegal backward transitions are blocked.

### Async processing model
When a payout is created:

1. funds are held immediately
2. payout is created in `pending`
3. the API schedules a Celery task on transaction commit
4. the **Celery worker** processes the payout
5. **Celery beat** periodically scans for pending/retryable payouts as a safety net

---

## Prerequisites

Install these locally before setup:

- **Python 3.11+** recommended
- **Node.js 20+** recommended
- **PostgreSQL**
- **Redis**

---

## Environment Variables

Create `backend/.env`.

Example:

```env
DEBUG=True
SECRET_KEY=your-secret-key

DB_NAME=playto_payout_engine
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432

CELERY_BROKER_URL=redis://127.0.0.1:6379/0
CELERY_RESULT_BACKEND=redis://127.0.0.1:6379/1
```

### Notes
- PostgreSQL is used as the primary database.
- Redis is required for Celery broker/result backend.
- The frontend uses `VITE_API_BASE_URL` and defaults to `http://127.0.0.1:8000/api/v1`.

Optional `frontend/.env`:

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1 ( 127.0.0.1 = localhost )
```

---

## Local Setup

## 1) Clone the repository

```bash
git clone <your-repo-url>
```

## 2) Backend setup

```bash
cd backend
python -m venv .venv
```

### Activate virtual environment

#### Windows (PowerShell)
```powershell
.\.venv\Scripts\Activate.ps1
```

#### Windows (cmd)
```cmd
.\.venv\Scripts\activate
```

#### macOS / Linux
```bash
source .venv/bin/activate
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Create PostgreSQL database
Create a PostgreSQL database named `payout_engine` or update `.env` to match your local database name.

### Run migrations

```bash
python manage.py migrate
```

### Seed demo data

```bash
python manage.py seed_data
```

### Start Django server

```bash
python manage.py runserver
```

Backend will run at:

```text
http://127.0.0.1:8000/
```

---

## 3) Start Redis

Make sure Redis is running locally.

Example:

If you are using Docker:

```bash
docker run -p 6379:6379 redis:7
```

---

## 4) Start Celery worker

Open a new terminal in `backend/` and activate the virtual environment, then run:

```bash
celery -A config worker --pool=solo -l info
```

This worker is responsible for actually processing payouts.

---

## 5) Start Celery beat

Open another terminal in `backend/` and activate the virtual environment, then run:

```bash
celery -A config beat -l info
```

Beat periodically dispatches:

- pending payouts
- retryable processing payouts

---

## 6) Frontend setup

Open a new terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend will run at:

```text
http://localhost:5173/
```

---

## API Endpoints

Base URL:

```text
http://127.0.0.1:8000/api/v1
```

### List merchants

```http
GET /api/v1/merchants/
```

Returns active merchants and their bank accounts.

### Merchant balance dashboard data

```http
GET /api/v1/merchants/<merchant_id>/balance/
```

Returns:
- merchant summary
- available balance
- held balance
- recent ledger entries

### Merchant payout history

```http
GET /api/v1/merchants/<merchant_id>/payouts/
```

Returns payout history for a merchant.

### Create payout request

```http
POST /api/v1/payouts
```

Required header:

```http
Idempotency-Key: <uuid>
```

Request body:

```json
{
  "merchant_id": 1,
  "bank_account_id": 1,
  "amount_paise": 5000
}
```

Success response example:

```json
{
  "id": 1,
  "merchant_id": 1,
  "bank_account_id": 1,
  "amount_paise": 5000,
  "status": "pending",
  "attempts_count": 0,
  "created_at": "2026-04-28T18:42:58.123456+00:00",
  "updated_at": "2026-04-28T18:42:58.123456+00:00"
}
```

---

## Idempotency Behavior

Payout creation requires `Idempotency-Key`.

Rules implemented:

- keys are scoped per merchant
- same key + same payload returns the **exact same saved response**
- same key + different payload returns a conflict
- in-flight duplicate requests return conflict instead of creating a duplicate payout
- idempotency records expire after 24 hours

---

## Concurrency Safety

Two simultaneous payout requests against the same merchant balance should not both reserve the same funds.

This implementation protects against overdraft using:

- `transaction.atomic()`
- `select_for_update()` row locking on the merchant
- balance recalculation inside the locked transaction

Result:
- exactly one payout can reserve funds
- the second conflicting request is rejected cleanly if balance is insufficient

---

## Retry Logic

If a payout remains in `processing` for more than **30 seconds**, it becomes retryable.

Retry behavior:

- exponential backoff
- maximum **3 attempts**
- after max attempts, payout is marked `failed`
- held funds are returned atomically on final failure

---

## Running Tests

From `backend/`:

```bash
python manage.py test payouts.tests
```

Included tests:

- **Idempotency test**
  - same request with same idempotency key returns same response
  - only one payout is created

- **Concurrency test**
  - two simultaneous payout requests against limited balance
  - exactly one succeeds
  - one is rejected due to insufficient available balance

---

## Seed Data

The project includes a management command to seed merchants, bank accounts, and credit ledger history.

Run:

```bash
python manage.py seed_data
```

Seeded merchants include demo agencies/freelancers with initial credit entries so the dashboard is usable immediately.

---

## Frontend Usage Flow

1. Select a merchant
2. Select a bank account
3. Enter payout amount in INR
4. Submit payout request
5. The UI polls periodically to show payout status updates

Dashboard sections:

- available balance
- held balance
- payout form
- payout history
- recent ledger activity