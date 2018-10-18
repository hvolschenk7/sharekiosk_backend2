from rest_framework.permissions import BasePermission, DjangoModelPermissions


class IsAuthenticatedSuperUser(BasePermission):
    """
    Allows access only to authenticated super users.
    """

    def has_permission(self, request, view):
        return (
            request.user is not None
            and request.user.is_authenticated
            and request.user.is_active
            and request.user.is_superuser
        )


class ModelPermissionsWithView(DjangoModelPermissions):
    """
    Adds the 'view' permission
    """

    def __init__(self):
        self.perms_map["GET"] = ["%(app_label)s.view_%(model_name)s"]
