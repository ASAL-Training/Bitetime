"""
Permission classes by role.

Use them on a view, for example:

    permission_classes = [IsChef]          # chefs only
    permission_classes = [IsStaff]         # waiters and chefs
    permission_classes = [IsWaiter | IsChef]  # same as IsStaff, DRF can combine them

Each class also requires a logged-in user, so there is no need to add IsAuthenticated.
"""

from rest_framework.permissions import BasePermission

from .models import User


class HasRole(BasePermission):
    """Base class: allows logged-in users whose role is in `roles`."""

    roles: tuple[str, ...] = ()
    message = "You do not have the role needed for this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.role in self.roles)


class IsCustomer(HasRole):
    roles = (User.Role.CUSTOMER,)
    message = "Only customers can do this."


class IsWaiter(HasRole):
    roles = (User.Role.WAITER,)
    message = "Only waiters can do this."


class IsChef(HasRole):
    roles = (User.Role.CHEF,)
    message = "Only chefs can do this."


class IsStaff(HasRole):
    """Restaurant staff: waiters and chefs. (Not Django's is_staff, which means admin access.)"""

    roles = (User.Role.WAITER, User.Role.CHEF)
    message = "Only restaurant staff can do this."
