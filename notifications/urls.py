"""مسیر صفحهٔ اعلان‌ها (فاز ۷الف)."""
from django.urls import path

from notifications import views

app_name = "notifications"

urlpatterns = [
    path("", views.NotificationsView.as_view(), name="index"),
]
