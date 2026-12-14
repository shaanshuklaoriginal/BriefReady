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
    path("b/<int:pk>/share/", views.share_create, name="share_create"),
    path("b/<int:pk>/share/<int:link_id>/revoke/", views.share_revoke, name="share_revoke"),
    path("b/<int:pk>/share/<int:link_id>/check/", views.share_check, name="share_check"),
    path("c/<slug:token>/", views.client_page, name="client"),
    path("b/<int:pk>/versions/", views.version_list, name="versions"),
    path("b/<int:pk>/versions/<int:number>/restore/", views.version_restore, name="restore"),
]
