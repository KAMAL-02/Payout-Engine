import threading
from uuid import uuid4
from unittest.mock import patch

from django.db import close_old_connections
from django.test import TransactionTestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from payouts.models import (
    BankAccount,
    IdempotencyRequest,
    LedgerEntry,
    LedgerEntryType,
    Merchant,
    Payout,
)
from payouts.services import create_payout_request, get_merchant_balance_summary


class PayoutIdempotencyTests(APITestCase):
    def setUp(self):
        self.merchant = Merchant.objects.create(
            name="Test Merchant",
            email="merchant@example.com",
        )
        self.bank_account = BankAccount.objects.create(
            merchant=self.merchant,
            account_holder_name="Test Merchant",
            bank_name="HDFC Bank",
            account_number="1234567890",
            ifsc_code="HDFC0001234",
        )
        LedgerEntry.objects.create(
            merchant=self.merchant,
            entry_type=LedgerEntryType.CREDIT,
            amount_paise=10_000,
        )
        self.url = reverse("payout-create")

    @patch("payouts.services.payout_processing_on_commit")
    def test_same_idempotency_key_returns_same_response_and_creates_one_payout(self, mock_on_commit):
        idempotency_key = str(uuid4())
        payload = {
            "merchant_id": self.merchant.id,
            "amount_paise": 5_000,
            "bank_account_id": self.bank_account.id,
        }

        first_response = self.client.post(
            self.url,
            data=payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=idempotency_key,
        )
        second_response = self.client.post(
            self.url,
            data=payload,
            format="json",
            HTTP_IDEMPOTENCY_KEY=idempotency_key,
        )

        print("\n[IDEMPOTENCY TEST] First response:", first_response.json())
        print("[IDEMPOTENCY TEST] Second response:", second_response.json())

        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(first_response.json(), second_response.json())

        self.assertEqual(Payout.objects.count(), 1)
        self.assertEqual(IdempotencyRequest.objects.count(), 1)
        self.assertEqual(
            LedgerEntry.objects.filter(entry_type=LedgerEntryType.HOLD).count(),
            1,
        )
        mock_on_commit.assert_called_once()


class PayoutConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.merchant = Merchant.objects.create(
            name="Concurrency Merchant",
            email="concurrency@example.com",
        )
        self.bank_account = BankAccount.objects.create(
            merchant=self.merchant,
            account_holder_name="Concurrency Merchant",
            bank_name="ICICI Bank",
            account_number="222233334444",
            ifsc_code="ICIC0001234",
        )
        LedgerEntry.objects.create(
            merchant=self.merchant,
            entry_type=LedgerEntryType.CREDIT,
            amount_paise=10_000,
        )

    @patch("payouts.services.payout_processing_on_commit")
    def test_two_simultaneous_payout_requests_only_allow_one_success(self, mock_on_commit):
        barrier = threading.Barrier(2)
        results = []
        results_lock = threading.Lock()

        def worker():
            close_old_connections()
            try:
                barrier.wait()
                result = create_payout_request(
                    merchant=self.merchant,
                    amount_paise=6_000,
                    bank_account_id=self.bank_account.id,
                    idempotency_key=uuid4(),
                )
            finally:
                close_old_connections()

            with results_lock:
                results.append(result)

        thread_one = threading.Thread(target=worker)
        thread_two = threading.Thread(target=worker)

        thread_one.start()
        thread_two.start()
        thread_one.join()
        thread_two.join()

        print("\n[CONCURRENCY TEST] Results:", results)

        self.assertEqual(len(results), 2)

        status_codes = sorted(result["status_code"] for result in results)
        self.assertEqual(status_codes, [201, 400])

        success_result = next(result for result in results if result["status_code"] == 201)
        failure_result = next(result for result in results if result["status_code"] == 400)

        self.assertEqual(success_result["response_body"]["amount_paise"], 6_000)
        self.assertEqual(success_result["response_body"]["status"], "pending")
        self.assertEqual(
            failure_result["response_body"]["detail"],
            "Insufficient available balance.",
        )

        self.assertEqual(Payout.objects.count(), 1)
        self.assertEqual(IdempotencyRequest.objects.count(), 2)
        self.assertEqual(
            LedgerEntry.objects.filter(entry_type=LedgerEntryType.HOLD).count(),
            1,
        )

        balance_summary = get_merchant_balance_summary(self.merchant.id)
        self.assertEqual(balance_summary["available_balance"], 4_000)
        self.assertEqual(balance_summary["held_balance"], 6_000)

        mock_on_commit.assert_called_once()
