from django.urls import path

from . import views

urlpatterns = [
    path("", views.MenuItemListView.as_view(), name="menu-list"),
    path("<int:pk>/", views.MenuItemDetailView.as_view(), name="menu-detail"),
    path("<int:pk>/thumbnail/", views.MenuItemThumbnailView.as_view(), name="menu-thumbnail"),
]
