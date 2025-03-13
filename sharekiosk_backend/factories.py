from django.test import RequestFactory, Client
from django.test.client import MULTIPART_CONTENT
from django_tenants.middleware.main import TenantMainMiddleware
from rest_framework.test import APIRequestFactory, APIClient


class TenantRequestFactory(RequestFactory):
    """Wraps the standard django test factory to make it tenant-aware"""

    #tm = TenantMainMiddleware(get_response)

    def __init__(self, tenant, **defaults):
        super().__init__(**defaults)
        self.tenant = tenant

    def get(self, path, data=None, secure=False, **extra):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().get(path, data=data, secure=secure, **extra)

    def post(
        self, path, data=None, content_type=MULTIPART_CONTENT, secure=False, **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().post(
            path, data=data, content_type=content_type, secure=secure, **extra
        )

    def head(self, path, data=None, secure=False, **extra):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().head(path, data=data, secure=secure, **extra)

    def trace(self, path, secure=False, **extra):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().trace(path, secure=secure, **extra)

    def options(
        self,
        path,
        data="",
        content_type="application/octet-stream",
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().options(
            path, data=data, content_type=content_type, secure=secure, **extra
        )

    def put(
        self,
        path,
        data="",
        content_type="application/octet-stream",
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().put(
            path, data=data, content_type=content_type, secure=secure, **extra
        )

    def patch(
        self,
        path,
        data="",
        content_type="application/octet-stream",
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().patch(
            path, data=data, content_type=content_type, secure=secure, **extra
        )

    def delete(
        self,
        path,
        data="",
        content_type="application/octet-stream",
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().delete(
            path, data=data, content_type=content_type, secure=secure, **extra
        )


class TenantAPIRequestFactory(APIRequestFactory):
    """Wraps the standard django rest framework test factory to make it tenant aware"""

    #tm = TenantMainMiddleware()

    def __init__(self, tenant, enforce_csrf_checks=False, **defaults):
        super().__init__(enforce_csrf_checks=enforce_csrf_checks, **defaults)
        self.tenant = tenant

    def get(self, path, data=None, **extra):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().get(path, data=data, **extra)

    def post(self, path, data=None, format=None, content_type=None, **extra):
        data, content_type = self._encode_data(data, format, content_type)

        return super().post(
            path, data=data, format=format, content_type=content_type, **extra
        )

    def put(self, path, data=None, format=None, content_type=None, **extra):
        data, content_type = self._encode_data(data, format, content_type)

        return super().put(
            path, data=data, format=format, content_type=content_type, **extra
        )

    def patch(self, path, data=None, format=None, content_type=None, **extra):
        data, content_type = self._encode_data(data, format, content_type)

        return super().patch(
            path, data=data, format=format, content_type=content_type, **extra
        )

    def delete(self, path, data=None, format=None, content_type=None, **extra):
        data, content_type = self._encode_data(data, format, content_type)

        return super().delete(
            path, data=data, format=format, content_type=content_type, **extra
        )

    def options(self, path, data=None, format=None, content_type=None, **extra):
        data, content_type = self._encode_data(data, format, content_type)

        return super().options(
            path, data=data, format=format, content_type=content_type, **extra
        )


class TenantClient(Client):
    """Wraps the standard django test client to make it tenant-aware"""

    #tm = TenantMainMiddleware()

    def __init__(self, tenant, enforce_csrf_checks=False, **defaults):
        super().__init__(enforce_csrf_checks, **defaults)
        self.tenant = tenant

    def get(self, path, data=None, follow=False, secure=False, **extra):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().get(path, data=data, follow=follow, secure=secure, **extra)

    def post(
        self,
        path,
        data=None,
        content_type=MULTIPART_CONTENT,
        follow=False,
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().post(
            path,
            data=data,
            content_type=content_type,
            follow=follow,
            secure=secure,
            **extra
        )

    def head(self, path, data=None, follow=False, secure=False, **extra):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().head(path, data=data, follow=follow, secure=secure, **extra)

    def options(
        self,
        path,
        data="",
        content_type="application/octet-stream",
        follow=False,
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().options(
            path,
            data=data,
            content_type=content_type,
            follow=follow,
            secure=secure,
            **extra
        )

    def patch(
        self,
        path,
        data="",
        content_type="application/octet-stream",
        follow=False,
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().patch(
            path,
            data=data,
            content_type=content_type,
            follow=follow,
            secure=secure,
            **extra
        )

    def put(
        self,
        path,
        data="",
        content_type="application/octet-stream",
        follow=False,
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().put(
            path,
            data=data,
            content_type=content_type,
            follow=follow,
            secure=secure,
            **extra
        )

    def delete(
        self,
        path,
        data="",
        content_type="application/octet-stream",
        follow=False,
        secure=False,
        **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().delete(
            path,
            data=data,
            content_type=content_type,
            follow=follow,
            secure=secure,
            **extra
        )

    def trace(self, path, data="", follow=False, secure=False, **extra):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().trace(path, data=data, follow=follow, secure=secure, **extra)


class TenantAPIClient(APIClient):
    """Wraps the standard django rest framework test client to make it tenant aware"""

    #tm = TenantMainMiddleware()

    def __init__(self, tenant, enforce_csrf_checks=False, **defaults):
        super().__init__(enforce_csrf_checks, **defaults)
        self.tenant = tenant

    def get(self, path, data=None, follow=False, **extra):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().get(path, data=data, follow=follow, **extra)

    def post(
        self, path, data=None, format=None, content_type=None, follow=False, **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().post(
            path,
            data=data,
            format=format,
            content_type=content_type,
            follow=follow,
            **extra
        )

    def put(
        self, path, data=None, format=None, content_type=None, follow=False, **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().put(
            path,
            data=data,
            format=format,
            content_type=content_type,
            follow=follow,
            **extra
        )

    def patch(
        self, path, data=None, format=None, content_type=None, follow=False, **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().patch(
            path,
            data=data,
            format=format,
            content_type=content_type,
            follow=follow,
            **extra
        )

    def delete(
        self, path, data=None, format=None, content_type=None, follow=False, **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().delete(
            path,
            data=data,
            format=format,
            content_type=content_type,
            follow=follow,
            **extra
        )

    def options(
        self, path, data=None, format=None, content_type=None, follow=False, **extra
    ):
        if "HTTP_HOST" not in extra:
            extra["HTTP_HOST"] = self.tenant.get_primary_domain().domain

        return super().options(
            path,
            data=data,
            format=format,
            content_type=content_type,
            follow=follow,
            **extra
        )
