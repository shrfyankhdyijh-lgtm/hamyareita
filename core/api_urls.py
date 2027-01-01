"""مسیرهای API نسخه‌دار v1 اپ core: ورود ایتا و کانال‌ها."""
from django.urls import path
from rest_framework.routers import DefaultRouter

from core import auth_api, channel_api

app_name = "core_api"

router = DefaultRouter()
router.register("channels", channel_api.ChannelViewSet, basename="channel")

urlpatterns = [
    path("auth/eitaa/", auth_api.EitaaLoginView.as_view(), name="auth-eitaa"),
    path("auth/logout/", auth_api.LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", auth_api.MeView.as_view(), name="auth-me"),
] + router.urls
