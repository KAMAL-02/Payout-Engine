from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from rest_framework.views import APIView

from payouts.models import Merchant
from payouts.serializers import LedgerEntrySerializer, MerchantSummarySerializer
from payouts.services import get_merchant_balance_summary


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
