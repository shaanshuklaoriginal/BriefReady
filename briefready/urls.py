from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("reviewer.urls")),
]

handler404 = "reviewer.views.not_found"
handler500 = "reviewer.views.server_error"
