from rest_framework import serializers

from payouts.models import BankAccount, LedgerEntry, Merchant, Payout


class MerchantSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Merchant
        fields = ["id", "name", "email", "is_active"]


class LedgerEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = LedgerEntry
        fields = ["id", "entry_type", "amount_paise", "payout_id", "created_at"]


class BankAccountSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = BankAccount
        fields = ["id", "account_holder_name", "bank_name", "account_number", "ifsc_code"]


class MerchantWithBankAccountsSerializer(serializers.ModelSerializer):
    bank_accounts = BankAccountSummarySerializer(many=True, read_only=True)

    class Meta:
        model = Merchant
        fields = ["id", "name", "email", "is_active", "bank_accounts"]


class PayoutCreateRequestSerializer(serializers.Serializer):
    amount_paise = serializers.IntegerField(min_value=1)
    bank_account_id = serializers.IntegerField(min_value=1)


class PayoutListItemSerializer(serializers.ModelSerializer):
    bank_account = BankAccountSummarySerializer(read_only=True)

    class Meta:
        model = Payout
        fields = [
            "id",
            "merchant_id",
            "amount_paise",
            "status",
            "attempts_count",
            "bank_account",
            "created_at",
            "updated_at",
        ]
