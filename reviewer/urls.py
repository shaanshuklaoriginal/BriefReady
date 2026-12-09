from django.urls import path

from . import views

app_name = "reviewer"

urlpatterns = [
    path("", views.index, name="index"),
    path("review/", views.review, name="review"),
    path("recheck/", views.recheck, name="recheck"),
    path("lang/", views.set_language, name="set_language"),
    path("save/", views.save, name="save"),
    path("saved/", views.saved_list, name="saved"),
    path("b/<int:pk>/", views.saved_detail, name="detail"),
    path("b/<int:pk>/delete/", views.delete, name="delete"),
]
