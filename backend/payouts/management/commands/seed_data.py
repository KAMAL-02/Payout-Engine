from django.core.management.base import BaseCommand
from django.db import transaction

from payouts.models import BankAccount, LedgerEntry, LedgerEntryType, Merchant


SEED_MERCHANTS = [
    {
        "name": "Acme Digital Studio",
        "email": "finance@acmedigital.com",
        "bank_account": {
            "account_holder_name": "Acme Digital Studio",
            "bank_name": "HDFC Bank",
            "account_number": "001234567890",
            "ifsc_code": "HDFC0001234",
        },
        "credit_history_paise": [250000, 125000, 80000],
    },
    {
        "name": "Rahul Freelance Services",
        "email": "rahul@freelanceservices.in",
        "bank_account": {
            "account_holder_name": "Rahul Sharma",
            "bank_name": "ICICI Bank",
            "account_number": "998877665544",
            "ifsc_code": "ICIC0004567",
        },
        "credit_history_paise": [90000, 45000],
    },
    {
        "name": "Bright Growth Agency",
        "email": "ops@brightgrowth.agency",
        "bank_account": {
            "account_holder_name": "Bright Growth Agency",
            "bank_name": "Axis Bank",
            "account_number": "556677889900",
            "ifsc_code": "UTIB0007890",
        },
        "credit_history_paise": [300000, 175000, 60000],
    },
]


class Command(BaseCommand):
    help = "Seed merchants, bank accounts, and credit ledger history"

    @transaction.atomic
    def handle(self, *args, **options):
        created_merchants = 0
        created_bank_accounts = 0
        created_credits = 0

        for merchant_seed in SEED_MERCHANTS:
            merchant, merchant_created = Merchant.objects.update_or_create(
                email=merchant_seed["email"],
                defaults={
                    "name": merchant_seed["name"],
                    "is_active": True,
                },
            )
            if merchant_created:
                created_merchants += 1
                self.stdout.write(self.style.SUCCESS(f"Created merchant: {merchant.name}"))
            else:
                self.stdout.write(f"Merchant already exists, updated: {merchant.name}")

            bank_account, bank_created = BankAccount.objects.update_or_create(
                merchant=merchant,
                account_number=merchant_seed["bank_account"]["account_number"],
                ifsc_code=merchant_seed["bank_account"]["ifsc_code"],
                defaults={
                    "account_holder_name": merchant_seed["bank_account"]["account_holder_name"],
                    "bank_name": merchant_seed["bank_account"]["bank_name"],
                    "is_active": True,
                },
            )
            if bank_created:
                created_bank_accounts += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  Created bank account: {bank_account.bank_name} - {bank_account.account_number}"
                    )
                )
            else:
                self.stdout.write(
                    f"  Bank account already exists, updated: {bank_account.bank_name} - {bank_account.account_number}"
                )

            existing_credit_count = merchant.ledger_entries.filter(
                entry_type=LedgerEntryType.CREDIT,
                payout__isnull=True,
            ).count()

            if existing_credit_count == 0:
                for amount_paise in merchant_seed["credit_history_paise"]:
                    LedgerEntry.objects.create(
                        merchant=merchant,
                        entry_type=LedgerEntryType.CREDIT,
                        amount_paise=amount_paise,
                    )
                    created_credits += 1
                self.stdout.write(
                    self.style.SUCCESS(
                        f"  Added {len(merchant_seed['credit_history_paise'])} credit ledger entries"
                    )
                )
            else:
                self.stdout.write(
                    f"  Credit history already present ({existing_credit_count} credit entries), skipping"
                )

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Seed complete."))
        self.stdout.write(f"Merchants created: {created_merchants}")
        self.stdout.write(f"Bank accounts created: {created_bank_accounts}")
        self.stdout.write(f"Credit ledger entries created: {created_credits}")
