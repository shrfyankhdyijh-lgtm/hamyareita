"""مسیرهای API فروش (نسخهٔ v1)."""
from django.urls import path
from rest_framework.routers import DefaultRouter

from sales import api

app_name = "sales_api"

router = DefaultRouter()
router.register("products", api.ProductViewSet, basename="product")
router.register("orders", api.OrderViewSet, basename="order")

urlpatterns = [
    path("customers/", api.CustomerListView.as_view(), name="customers"),
    path("summary/", api.SalesSummaryView.as_view(), name="summary"),
] + router.urls
