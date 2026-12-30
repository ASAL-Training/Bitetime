from django.urls import path

from . import views

urlpatterns = [
    path("presigned-url/", views.UploadLinkView.as_view(), name="media-presigned-url"),
]
