from django.urls import path

from content_tools import views

app_name = "content_tools"

urlpatterns = [
    path("", views.ContentView.as_view(), name="index"),
]
