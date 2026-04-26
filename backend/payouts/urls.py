from django.urls import path

from payouts.views import MerchantBalanceView


urlpatterns = [
    path("merchants/<int:merchant_id>/balance/", MerchantBalanceView.as_view(), name="merchant-balance"),
]
