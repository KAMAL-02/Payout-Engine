# Payout Engine

The system models the core money movement between merchant credits and INR payouts, with a focus on:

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

## Prerequisites

Install these locally before setup:

- **Python 3.11+** recommended
- **Node.js 20+** recommended
- A **PostgreSQL database** connection
- A **Redis** connection for Celery

---

## Environment Variables

Create `backend/.env`.

Example using **Neon Postgres** + **Upstash Redis**:

```env
DEBUG=True
SECRET_KEY=your-secret-key
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173

DB_NAME=<your-db>
DB_USER=<your-db-user>
DB_PASSWORD=your-db-password
DB_HOST=<your-db-host>
DB_PORT=5432
DBSSLMODE=require ( if required by your provider )
DBCHANNELBINDING=require  ( if required by your provider )

CELERY_BROKER_URL=<your-redis-url>
```

create `frontend/.env`:

```env
VITE_API_BASE_URL=http://localhost:8000/api/v1
```

---

## Local Setup

## 1) Clone the repository

```bash
git clone <your-repo-url>
cd playto-payout-engine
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

### Create `backend/.env`
Before running the backend, create `backend/.env` using the example in the **Environment Variables** section above.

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

## 3) Start Celery worker

Open a new terminal in `backend/` and activate the virtual environment, then run:

```bash
celery -A config worker --pool=solo -l info
```

This worker connects to the Redis URL configured in `CELERY_BROKER_URL` and is responsible for actually processing payouts.

---

## 4) Start Celery beat

Open another terminal in `backend/` and activate the virtual environment, then run:

```bash
celery -A config beat -l info
```

Beat uses the same Redis configuration and periodically dispatches:

- pending payouts
- retryable processing payouts

---

## 5) Frontend setup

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

<img width="1007" height="621" alt="image" src="https://github.com/user-attachments/assets/82df3adf-6c1f-4cb3-8e5e-bc6650a3e5bc" />


### Ledger model
All money is stored in **paise** as integers.

Ledger entry types:

- `credit` → inbound merchant funds
- `hold` → funds reserved for a payout request
- `debit` → successful payout settlement
- `release` → held funds returned on payout failure

### Balance rules
<img width="750" height="369" alt="image" src="https://github.com/user-attachments/assets/aa4ba162-e067-4659-8c38-15d7545be182" />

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
