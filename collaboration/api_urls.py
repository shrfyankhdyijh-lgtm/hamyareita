"""مسیرهای API فرصت‌های همکاری (نسخهٔ v1) — انتخاب `/api/v1/opportunities/`."""
from rest_framework.routers import DefaultRouter

from collaboration import api

app_name = "collaboration_api"

router = DefaultRouter()
router.register("opportunities", api.OpportunityViewSet, basename="opportunity")

urlpatterns = router.urls
