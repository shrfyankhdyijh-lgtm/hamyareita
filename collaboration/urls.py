from django.urls import path

from collaboration import views

app_name = "collaboration"

urlpatterns = [
    path("", views.CollaborationView.as_view(), name="index"),
]
