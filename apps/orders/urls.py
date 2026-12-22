from django.urls import path

from . import views

urlpatterns = [
    path("", views.OrderListCreateView.as_view(), name="order-list"),
    path("<int:pk>/", views.OrderDetailView.as_view(), name="order-detail"),
    path("<int:pk>/queue/", views.QueueOrderView.as_view(), name="order-queue"),
    path("<int:pk>/start-prep/", views.StartPrepView.as_view(), name="order-start-prep"),
    path("<int:pk>/mark-ready/", views.MarkReadyView.as_view(), name="order-mark-ready"),
    path("<int:pk>/serve/", views.ServeOrderView.as_view(), name="order-serve"),
]
