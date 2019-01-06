from contextlib import contextmanager

import dramatiq
import pytest
from rest_framework.authtoken.models import Token
from unsync import unsync
from django.conf import settings
from django.db import connection
from pytest_django.lazy_django import skip_if_no_django
from pytest_socket import socket_allow_hosts
from selenium.webdriver.support.expected_conditions import staleness_of
from selenium.webdriver.support.wait import WebDriverWait

from atrade_backend.registry.signals import update_registry_client_record
from .users.tests.factories import UserFactory
from django.db.models.signals import post_save

from django_tenants.test.cases import TenantTestCase
from django_tenants.utils import get_tenant_model, get_tenant_domain_model

from .comments.signals import log_changes
from .clients.models import (
    AddressModel,
    AlternateContact,
    BankAccount,
    Client,
    Company,
    Contact,
    JuristicPersonModel,
    PostalAddress,
    Individual,
    ResidentialAddress,
    Trust,
)

from django.core.management import call_command
from selenium import webdriver

from .users.models import User

from faker import Faker

fake = Faker()


def pytest_runtest_setup():
    # Restrict all socket calls in order to prevent unintended web traffic during test runs. Use
    # @pytest.mark.enable_socket to enable socket connections on a per-test basis, or
    # @pytest.mark.allow_hosts(['<ip address>]) to allow connections to specific hosts.
    #
    # See: https://github.com/miketheman/pytest-socket for details.
    socket_allow_hosts(allowed=["localhost", "127.0.0.1", "::1"])

    # Disconnect listeners that require a full django client to be running
    disconnect_signal_listeners()


@pytest.fixture
def unsync_event_loop(event_loop):
    # Force unsync to use the same event loop as pytest-asyncio
    # See: https://github.com/pytest-dev/pytest-asyncio#event_loop

    # Stop the current unsync loop
    current_loop = unsync.loop
    if current_loop != event_loop:
        try:
            current_loop.call_soon_threadsafe(current_loop.stop)
        except RuntimeError:
            # Loop already closed.
            pass

    # Use pytest-asyncio's event loop instead
    unsync.loop = event_loop


@pytest.fixture(autouse=True)
def media_storage(settings, tmpdir):
    settings.MEDIA_ROOT = tmpdir.strpath


@pytest.fixture
def user() -> settings.AUTH_USER_MODEL:
    return UserFactory()


@contextmanager
def wait_for_page_load(browser, element_ref=None, timeout=15):
    """
    Used in Selenium tests to ensure that page load has been completed.
    :param browser: The Selenium webdriver instance to use.
    :param element_ref: Reference element to use to detect change. Defaults to the root 'html' tag.
    :param timeout: Maximum wait time before exception is raised.
    :return:
    """
    if element_ref is None:
        element_ref = browser.find_element_by_tag_name("html")
    WebDriverWait(browser, timeout).until(staleness_of(element_ref))
    yield


@contextmanager
def wait_for_ajax(browser, timeout=15):
    """
    Used in Selenium tests to ensure that all Ajax calls have been completed.
    :param browser: The Selenium webdriver instance to use.
    :param timeout: Maximum wait time before exception is raised.
    :return:
    """
    wait = WebDriverWait(browser, timeout)
    try:
        wait.until(lambda browser: browser.execute_script("return jQuery.active") == 0)
        wait.until(
            lambda browser: browser.execute_script("return document.readyState")
            == "complete"
        )
    except Exception as e:
        pass
    yield


def disconnect_signal_listeners():
    # Disconnect all log_changes listeners that require a full Django client to be running
    post_save.disconnect(log_changes, sender=User)
    post_save.disconnect(log_changes, sender=Client)
    post_save.disconnect(log_changes, sender=JuristicPersonModel)
    post_save.disconnect(log_changes, sender=Individual)
    post_save.disconnect(log_changes, sender=Company)
    post_save.disconnect(log_changes, sender=Trust)
    post_save.disconnect(log_changes, sender=Contact)
    post_save.disconnect(log_changes, sender=AddressModel)
    post_save.disconnect(log_changes, sender=PostalAddress)
    post_save.disconnect(log_changes, sender=ResidentialAddress)
    post_save.disconnect(log_changes, sender=BankAccount)
    post_save.disconnect(log_changes, sender=AlternateContact)

    # Disconnect signal listener for updating registry Client records.
    post_save.disconnect(update_registry_client_record, sender=Client)


@pytest.fixture(scope="module")
def banks(django_db_blocker):
    with django_db_blocker.unblock():
        call_command("loaddata", "bank.json")


@pytest.fixture(scope="module")
def identifier_types(django_db_blocker):
    with django_db_blocker.unblock():
        call_command("loaddata", "identifier_type.json")


@pytest.fixture(scope="module")
def client_groups(django_db_blocker):
    with django_db_blocker.unblock():
        call_command("loaddata", "client_group.json")


@pytest.fixture(scope="session")
def tenant(django_db_blocker):
    """
    Based on django_tenants.test.cases.TenantTestCase. Configures a generic 'test' django tenant that can
    be used in tests.

    django_tenants.postgresql_backend.base.DatabaseWrapper provides methods for switching between public
    (connection.set_schema_to_public) and test tenants (connection.set_tenant), and also getting the current tenant
    from the database connection (connection.get_tenant).
    :param django_db_blocker: wrapper for enabling database access
    :return:
    """
    with django_db_blocker.unblock():
        TenantTestCase.sync_shared()
        TenantTestCase.add_allowed_test_domain()
        tenant = get_tenant_model()(schema_name=TenantTestCase.get_test_schema_name())
        TenantTestCase.setup_tenant(tenant)
        tenant.save(verbosity=TenantTestCase.get_verbosity())

        # Set up domain
        tenant_domain = TenantTestCase.get_test_tenant_domain()
        domain = get_tenant_domain_model()(tenant=tenant, domain=tenant_domain)
        TenantTestCase.setup_domain(domain)
        domain.save()

        connection.set_tenant(tenant)
        return tenant


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, tenant, django_db_blocker):
    """
    This fixture is just a means for bootstrapping the 'tenant' fixture above as soon as the test database is created.
    """
    pass


@pytest.fixture
def logged_in_user(client, django_user_model):

    username = fake.pystr(max_chars=8)
    password = fake.word()
    first_name = fake.first_name()
    last_name = fake.last_name()

    user = django_user_model.objects.create_user(
        username=username, password=password, first_name=first_name, last_name=last_name
    )
    client.login(username=username, password=password)

    return user


@pytest.fixture
def api_user(api_client, django_user_model):
    username = fake.pystr(max_chars=8)
    password = fake.word()
    first_name = fake.first_name()
    last_name = fake.last_name()

    user = django_user_model.objects.create_user(
        username=username, password=password, first_name=first_name, last_name=last_name, auth_token=Token()
    )

    return user


@pytest.fixture(scope="module")
def browser(request):
    """Provide a selenium webdriver instance."""
    # SetUp
    options = webdriver.FirefoxOptions()
    options.headless = True

    browser = webdriver.Firefox(options=options)

    yield browser

    # TearDown
    browser.quit()


@pytest.fixture()
def client():
    """
    Wrapper for the regular django.test.Client test client instance to make it tenant-aware.
    """
    skip_if_no_django()

    from atrade_backend.factories import TenantClient

    return TenantClient(connection.tenant)


@pytest.fixture()
def api_client():
    """
    Wrapper for the regular rest_framework.test.APIClient test client instance to make it tenant-aware.
    """
    skip_if_no_django()

    from atrade_backend.factories import TenantAPIClient

    return TenantAPIClient(connection.tenant)


@pytest.fixture()
def rf():
    """
    Wrapper for the regular django.test.RequestFactory instance to make it tenant-aware.
    """
    skip_if_no_django()

    from atrade_backend.factories import TenantRequestFactory

    return TenantRequestFactory(connection.tenant)


@pytest.fixture()
def api_rf():
    """
    Wrapper for the regular rest_framework.test.APIRequestFactory instance to make it tenant-aware.
    """
    skip_if_no_django()

    from atrade_backend.factories import TenantAPIRequestFactory

    return TenantAPIRequestFactory(connection.tenant)


@pytest.fixture
def authenticated_browser(browser, client, live_server, logged_in_user):
    """
    Return a browser instance with logged-in user session.

    see: https://flowfx.de/blog/test-django-with-selenium-pytest-and-user-authentication/

    """

    cookie = client.cookies["sessionid"]

    browser.get(live_server.url)
    browser.add_cookie(
        {"name": "sessionid", "value": cookie.value, "secure": False, "path": "/"}
    )
    browser.refresh()

    return browser


@pytest.fixture
def admin_browser(browser, client, live_server, admin_user):
    client.force_login(admin_user)
    cookie = client.cookies["sessionid"]

    browser.get(live_server.url)
    browser.add_cookie(
        {"name": "sessionid", "value": cookie.value, "secure": False, "path": "/"}
    )
    browser.refresh()

    return browser


@pytest.fixture(autouse=True)
def patch_get_current_authenticated_user(monkeypatch, logged_in_user):
    """
    Ensure that we always have a user available for the 'created_by' and 'changed_by' fields, even when
    django_currentuser.middleware.ThreadLocalUserMiddleware middleware is not available.
    """

    def get_current_authenticated_user():
        return logged_in_user

    monkeypatch.setattr(
        "atrade_backend.core.fields.get_current_authenticated_user",
        get_current_authenticated_user,
    )


@pytest.fixture
def broker():
    """
    Broker fixture for testing dramatiq - see: https://github.com/Bogdanp/django_dramatiq#using-pytest-django
    :return:
    """
    broker = dramatiq.get_broker()
    broker.flush_all()
    return broker


@pytest.fixture
def worker(broker):
    """
    Worker fixture for testing dramatiq - see: https://github.com/Bogdanp/django_dramatiq#using-pytest-django
    :return:
    """
    worker = dramatiq.Worker(broker, worker_timeout=100)
    worker.start()
    yield worker
    worker.stop()
