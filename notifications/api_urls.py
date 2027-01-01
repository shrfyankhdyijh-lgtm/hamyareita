"""
مسیرهای API اعلان‌ها (نسخهٔ v1).

    * `/api/v1/notifications/`            → فهرست اعلان‌های من
    * `/api/v1/notifications/<id>/`       → جزئیات (فقط گیرنده)
    * `/api/v1/notifications/<id>/read/`  → خواندن یک اعلان
    * `/api/v1/notifications/read-all/`   → خواندن همه
    * `/api/v1/notifications/unread-count/` → شمارش خوانده‌نشده‌ها
"""
from django.urls import path

from notifications import api

app_name = "notifications_api"

notification_view = api.NotificationViewSet.as_view

urlpatterns = [
    path(
        "notifications/",
        notification_view({"get": "list"}),
        name="notification-list",
    ),
    path(
        "notifications/unread-count/",
        notification_view({"get": "unread_count"}),
        name="notification-unread-count",
    ),
    path(
        "notifications/read-all/",
        notification_view({"post": "read_all"}),
        name="notification-read-all",
    ),
    path(
        "notifications/<int:pk>/",
        notification_view({"get": "retrieve"}),
        name="notification-detail",
    ),
    path(
        "notifications/<int:pk>/read/",
        notification_view({"post": "read"}),
        name="notification-read",
    ),
]
