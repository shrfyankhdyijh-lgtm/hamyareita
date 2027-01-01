"""
مسیرهای API همکاری (نسخهٔ v1).

    * فرصت‌ها: `/api/v1/opportunities/` (روتر) و `/api/v1/opportunities/<id>/requests/`
    * درخواست‌ها: `/api/v1/collaboration/requests/...` (مسیرهای صریح، چون
      اکشن‌های جمعی `received`/`sent` و آیتمی `cancel`/`accept`/`reject` هستند)
"""
from django.urls import path
from rest_framework.routers import DefaultRouter

from collaboration import api

app_name = "collaboration_api"

router = DefaultRouter()
router.register("opportunities", api.OpportunityViewSet, basename="opportunity")

request_view = api.CollaborationRequestViewSet.as_view

urlpatterns = [
    path(
        "collaboration/requests/received/",
        request_view({"get": "received"}),
        name="collaboration-request-received",
    ),
    path(
        "collaboration/requests/sent/",
        request_view({"get": "sent"}),
        name="collaboration-request-sent",
    ),
    path(
        "collaboration/requests/<int:pk>/",
        request_view({"get": "retrieve"}),
        name="collaboration-request-detail",
    ),
    path(
        "collaboration/requests/<int:pk>/cancel/",
        request_view({"post": "cancel"}),
        name="collaboration-request-cancel",
    ),
    path(
        "collaboration/requests/<int:pk>/accept/",
        request_view({"post": "accept"}),
        name="collaboration-request-accept",
    ),
    path(
        "collaboration/requests/<int:pk>/reject/",
        request_view({"post": "reject"}),
        name="collaboration-request-reject",
    ),
] + router.urls
