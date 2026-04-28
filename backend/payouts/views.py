from uuid import UUID

from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from payouts.models import Merchant
from payouts.serializers import (
    LedgerEntrySerializer,
    MerchantSummarySerializer,
    MerchantWithBankAccountsSerializer,
    PayoutCreateRequestSerializer,
    PayoutListItemSerializer,
)
from payouts.services import create_payout_request, get_merchant_balance_summary


class MerchantListView(APIView):
    def get(self, request):
        merchants = Merchant.objects.filter(is_active=True).prefetch_related("bank_accounts")
        response_data = {
            "count": merchants.count(),
            "results": MerchantWithBankAccountsSerializer(merchants, many=True).data,
        }
        return Response(response_data)


class MerchantBalanceView(APIView):
    def get(self, request, merchant_id):
        merchant = get_object_or_404(Merchant, pk=merchant_id)
        balance_summary = get_merchant_balance_summary(merchant_id=merchant.id)
        recent_ledger_entries = merchant.ledger_entries.all()[:10]

        response_data = {
            "merchant": MerchantSummarySerializer(merchant).data,
            "balances": balance_summary,
            "recent_ledger_entries": LedgerEntrySerializer(recent_ledger_entries, many=True).data,
        }
        return Response(response_data)


class PayoutCreateView(APIView):
    def post(self, request):
        merchant_id = request.data.get("merchant_id")
        if not merchant_id:
            return Response({"detail": "merchant_id is required."}, status=400)

        merchant = get_object_or_404(Merchant, pk=merchant_id)

        idempotency_key = request.headers.get("Idempotency-Key")
        if not idempotency_key:
            return Response({"detail": "Idempotency-Key header is required."}, status=400)

        try:
            parsed_idempotency_key = UUID(idempotency_key)
        except ValueError:
            return Response({"detail": "Idempotency-Key must be a valid UUID."}, status=400)

        serializer = PayoutCreateRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        result = create_payout_request(
            merchant=merchant,
            amount_paise=serializer.validated_data["amount_paise"],
            bank_account_id=serializer.validated_data["bank_account_id"],
            idempotency_key=parsed_idempotency_key,
        )
        return Response(result["response_body"], status=result["status_code"])


class MerchantPayoutListView(APIView):
    def get(self, request, merchant_id):
        merchant = get_object_or_404(Merchant, pk=merchant_id)
        payouts = merchant.payouts.select_related("bank_account").all()

        response_data = {
            "merchant": MerchantSummarySerializer(merchant).data,
            "count": payouts.count(),
            "results": PayoutListItemSerializer(payouts, many=True).data,
        }
        return Response(response_data)
