from rest_framework.permissions import BasePermission

from .models import User


class IsAdminRole(BasePermission):
    message = 'Admin role required.'

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and user.role == User.Role.ADMIN)


class IsTechnicianOrAdmin(BasePermission):
    message = 'Technician or Admin role required for stock operations.'

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role in (User.Role.TECHNICIAN, User.Role.ADMIN)
        )


class IsAuditorOrAdmin(BasePermission):
    message = 'Auditor or Admin role required to view the auditor dashboard.'

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and user.role in (User.Role.AUDITOR, User.Role.ADMIN)
        )
