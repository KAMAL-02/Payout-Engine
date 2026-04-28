from django.urls import path

from payouts.views import MerchantBalanceView, MerchantListView, MerchantPayoutListView, PayoutCreateView


urlpatterns = [
    path("merchants/", MerchantListView.as_view(), name="merchant-list"),
    path("merchants/<int:merchant_id>/balance/", MerchantBalanceView.as_view(), name="merchant-balance"),
    path("merchants/<int:merchant_id>/payouts/", MerchantPayoutListView.as_view(), name="merchant-payout-list"),
    path("payouts", PayoutCreateView.as_view(), name="payout-create"),
]
