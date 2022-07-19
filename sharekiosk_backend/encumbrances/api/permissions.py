from rest_framework import permissions


class EncumbranceViewPermission(permissions.BasePermission):
    def has_permission(self, request, view):

        return request.user is not None and request.user.has_perm("encumbrances.view_encumbrance")
