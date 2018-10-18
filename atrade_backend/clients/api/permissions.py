from rest_framework import permissions


class ClientViewPermission(permissions.BasePermission):
    def has_permission(self, request, view):

        return request.user is not None and request.user.has_perm("clients.view_client")
