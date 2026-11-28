from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AuditorDashboardView,
    CustomTokenObtainPairView,
    LoadPalletView,
    MeView,
    ShuttleStatusView,
    UnloadPalletView,
    UserDetailView,
    UserListCreateView,
    WarehouseLocationsView,
    health_check,
)

urlpatterns = [
    path('health/', health_check, name='health-check'),
    path('api/auth/login/', CustomTokenObtainPairView.as_view(), name='token-obtain-pair'),
    path('api/auth/refresh/', TokenRefreshView.as_view(), name='token-refresh'),
    path('api/auth/me/', MeView.as_view(), name='auth-me'),
    path('api/warehouse/locations/', WarehouseLocationsView.as_view(), name='warehouse-locations'),
    path('api/warehouse/load/', LoadPalletView.as_view(), name='warehouse-load'),
    path('api/warehouse/unload/', UnloadPalletView.as_view(), name='warehouse-unload'),
    path('api/shuttle/', ShuttleStatusView.as_view(), name='shuttle-status'),
    path('api/auditor/dashboard/', AuditorDashboardView.as_view(), name='auditor-dashboard'),
    path('api/users/', UserListCreateView.as_view(), name='user-list-create'),
    path('api/users/<int:pk>/', UserDetailView.as_view(), name='user-detail'),
]
