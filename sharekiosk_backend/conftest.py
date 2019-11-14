import importlib
from collections import OrderedDict
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from shutil import copyfile, move

import coreapi
import dramatiq
import pytest
import redis
from django.utils import timezone
from django.conf import settings
from django.db import connection
from pytest_django.lazy_django import skip_if_no_django
from pytest_socket import socket_allow_hosts
from selenium.webdriver.support.expected_conditions import staleness_of
from selenium.webdriver.support.wait import WebDriverWait

from dramatiq import rate_limits
from dramatiq.rate_limits import backends

from config.settings.wtfix import base
from wtfix.conf import settings as wtfix_settings

from sharekiosk_backend.brokers.tests.factories import BrokerFactory
from sharekiosk_backend.clickatell import tasks as clickatell_tasks
from sharekiosk_backend.clients.tests.factories import (
    IndividualClientFactory,
    IdentifierTypeFixtureFactory,
    ClientGroupFixtureFactory,
    BankFixtureFactory,
)
from sharekiosk_backend.market.tests.factories import SecurityFactory
from sharekiosk_backend.registry.models import Holdings
from sharekiosk_backend.registry.tests.factories import HoldingsFactory
from sharekiosk_backend.users import tasks as user_tasks

from .users.tests.factories import UserFactory, get_test_password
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
    CashInstruction,
    Document,
)

from django.core.management import call_command
from selenium import webdriver

from .users.models import User

from faker import Faker

fake = Faker()


def set_test_protocol():
    mod_name, class_name = base.CONNECTIONS["test"]["PROTOCOL"].rsplit(".", 1)
    module = importlib.import_module(mod_name)
    protocol_class = getattr(module, class_name)

    wtfix_settings.protocol = protocol_class


@pytest.fixture(autouse=True, params=[base.MARKET_DATA_SETTINGS])
def connection_setup(request):
    # Run test suite for each connection (and different protocols) individually
    base.CONNECTIONS = {"test": request.param}
    set_test_protocol()


@pytest.fixture(scope="session", autouse=True)
def global_setup(request):
    """
    Contains all of the non-database related test setup routines that need to be run at test setup.
    """
    # Restrict all socket calls in order to prevent unintended web traffic during test runs. Use
    # @pytest.mark.enable_socket to enable socket connections on a per-test basis, or
    # @pytest.mark.allow_hosts(['<ip address>]) to allow connections to specific hosts.
    #
    # See: https://github.com/miketheman/pytest-socket for details.
    socket_allow_hosts(allowed=["localhost", "127.0.0.1", "::1"])

    # Disconnect listeners that require a full django client to be running
    disconnect_signal_listeners()

    # Don't send any text messages during testing
    disable_sms_sending()

    # Don't try to throttle email sending
    disable_email_throttling()

    # Don't perform any REST API calls
    disable_rest_api_actions()

    # Don't try to update registry client records
    disable_registry_updates()

    # Don't try to submit messages via WTFIX
    disable_redis_publishing()

    # Don't perform connection status checks during testing
    JavaScriptDisabler.disable_connection_status_checks()
    request.addfinalizer(JavaScriptDisabler.enable_connection_status_checks)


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
    post_save.disconnect(log_changes, sender=CashInstruction)
    post_save.disconnect(log_changes, sender=Document)


def dummy_send_text_message(client, message):
    """
    Just returns an empty message stub
    """
    return {"messages": [], "errorCode": None, "error": None, "errorDescription": None}


def disable_sms_sending():
    clickatell_tasks.send_text_message = dummy_send_text_message
    clickatell_tasks.send_text_message.send = dummy_send_text_message


def disable_email_throttling():
    backend = backends.redis.RedisBackend()
    user_tasks.EMAIL_THROTTLE = rate_limits.WindowRateLimiter(
        backend, "email-mutex", limit=999, window=1
    )


def dummy_action(*args, **kwargs):
    """
    Just returns an empty action response stub
    """
    return OrderedDict(
        [
            (
                "DummyAction",
                OrderedDict(
                    [
                        ("DummyProperty1", "DummyValue1"),
                        ("DummyProperty2", "DummyValue2"),
                        ("DummyProperty3", "DummyValue3"),
                    ]
                ),
            ),
            ("ResponseId", 1),
            ("Result", 1),
            ("Reason", None),
        ]
    )


def disable_rest_api_actions():
    coreapi.Client.action = dummy_action


def disable_registry_updates():
    Client._update_registry_client_record = lambda x: None


def disable_redis_publishing():
    redis.Redis.publish = lambda x, y, z: 0


class JavaScriptDisabler:
    """
    Fairly hacky way of preventing connection status checks during testing - can't think of better alternative :(
    Replaces 'project.js' with a version from the 'test' folder that does not include the status checking JavaScript.
    """

    PROJECT = (
        Path(settings.ROOT_DIR) / "sharekiosk_backend" / "static" / "js" / "project.js"
    )
    PROJECT_BAK = (
        Path(settings.ROOT_DIR)
        / "sharekiosk_backend"
        / "static"
        / "js"
        / "project.js.bak"
    )
    PROJECT_TEST = (
        Path(settings.ROOT_DIR)
        / "sharekiosk_backend"
        / "static"
        / "js"
        / "tests"
        / "project.js"
    )

    @classmethod
    def enable_connection_status_checks(cls):
        move(cls.PROJECT_BAK, cls.PROJECT)

    @classmethod
    def disable_connection_status_checks(cls):
        move(cls.PROJECT, cls.PROJECT_BAK)
        copyfile(cls.PROJECT_TEST, cls.PROJECT)


@pytest.fixture(scope="session")
def django_db_setup(
    django_db_setup, django_db_createdb, django_db_keepdb, django_db_blocker
):
    """
    Based on django_tenants.test.cases.TenantTestCase. Configures a generic 'test' django tenant that can
    be used in tests.

    django_tenants.postgresql_backend.base.DatabaseWrapper provides methods for switching between public
    (connection.set_schema_to_public) and test tenants (connection.set_tenant), and also getting the current tenant
    from the database connection (connection.tenant).
    :param django_db_blocker: wrapper for enabling database access
    :return:
    """
    if django_db_createdb:
        with django_db_blocker.unblock():
            TenantTestCase.sync_shared()
            # Use the broker factory for the initial configuration of the new test broker instance.
            tenant = BrokerFactory.build(
                schema_name=TenantTestCase.get_test_schema_name()
            )
            # tenant = get_tenant_model()(
            #     schema_name=TenantTestCase.get_test_schema_name()
            # )
            TenantTestCase.setup_tenant(
                tenant
            )  # Retain in case future versions of django-tenants do some standard setup.
            tenant.save(verbosity=TenantTestCase.get_verbosity())

            # Set up domain
            tenant_domain = TenantTestCase.get_test_tenant_domain()
            domain = get_tenant_domain_model()(tenant=tenant, domain=tenant_domain)
            TenantTestCase.setup_domain(domain)
            domain.save()

            connection.set_tenant(tenant)

    if django_db_keepdb:
        with django_db_blocker.unblock():
            TenantTestCase.add_allowed_test_domain()
            tenant = get_tenant_model().objects.get(
                schema_name=TenantTestCase.get_test_schema_name()
            )
            connection.set_tenant(tenant)


@pytest.fixture
def fee_fixtures(db, client_group_fixtures):
    call_command("loaddata", "broker_commission.json")
    call_command("loaddata", "exchange_fee.json")
    call_command("loaddata", "vat.json")
    call_command("loaddata", "stt.json")


@pytest.fixture
def identifier_type_fixtures(db):
    IdentifierTypeFixtureFactory.create_all()


@pytest.fixture
def client_group_fixtures(db):
    ClientGroupFixtureFactory.create_all()


@pytest.fixture
def bank_fixtures(db):
    BankFixtureFactory.create_all()


@pytest.fixture(autouse=True)
def media_storage(settings, tmpdir):
    settings.MEDIA_ROOT = tmpdir.strpath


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
    except Exception:
        pass
    yield


@pytest.fixture
def broker():
    """
    Broker fixture for testing dramatiq - see: https://github.com/Bogdanp/django_dramatiq#using-pytest-django

    NOTE: Tests also need to include the 'transactional_db' fixture for
          django_dramatiq.middleware.AdminMiddleware to work.
    """
    broker = dramatiq.get_broker()
    broker.emit_after("process_boot")
    broker.flush_all()
    return broker


@pytest.fixture
def worker(broker):
    """
    Worker fixture for testing dramatiq - see: https://github.com/Bogdanp/django_dramatiq#using-pytest-django

    NOTE: Tests also need to include the 'transactional_db' fixture for
          django_dramatiq.middleware.AdminMiddleware to work.
    """
    worker = dramatiq.Worker(broker, worker_timeout=100)
    worker.start()
    yield worker
    worker.stop()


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


@pytest.fixture
def client():
    """
    Wrapper for the regular django.test.Client test client instance to make it tenant-aware.
    """
    skip_if_no_django()

    from sharekiosk_backend.factories import TenantClient

    return TenantClient(connection.tenant)


@pytest.fixture
def api_client():
    """
    Wrapper for the regular rest_framework.test.APIClient test client instance to make it tenant-aware.
    """
    skip_if_no_django()

    from sharekiosk_backend.factories import TenantAPIClient

    return TenantAPIClient(connection.tenant)


@pytest.fixture
def rf():
    """
    Wrapper for the regular django.test.RequestFactory instance to make it tenant-aware.
    """
    skip_if_no_django()

    from sharekiosk_backend.factories import TenantRequestFactory

    return TenantRequestFactory(connection.tenant)


@pytest.fixture
def api_rf():
    """
    Wrapper for the regular rest_framework.test.APIRequestFactory instance to make it tenant-aware.
    """
    skip_if_no_django()

    from sharekiosk_backend.factories import TenantAPIRequestFactory

    return TenantAPIRequestFactory(connection.tenant)


@pytest.fixture
def user() -> settings.AUTH_USER_MODEL:
    """A general-purpose user instance"""
    return UserFactory.create()


@pytest.fixture
def logged_in_user(db, client, user):
    """A user that is logged in via session authentication (i.e. Django-backend user)"""

    client.login(username=user.username, password=get_test_password())

    return user


@pytest.fixture
def api_user(db):
    """
    A user with a related Token that has been persisted to the db. Can be used for tests that make use of
    HTTP authentication (i.e. external client users)
    """
    return UserFactory.create()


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
        "sharekiosk_backend.core.fields.get_current_authenticated_user",
        get_current_authenticated_user,
    )


@pytest.fixture
def proto_client_individual_with_holdings(db):
    # A client with holdings assigned
    now = timezone.now()
    client = IndividualClientFactory.create(account_id="12345", client_id="54321")

    HoldingsFactory.create(  # Cash holdings
        account_id=client.account_id,
        client_id=client.client_id,
        available_cash=Decimal(50.00),
        locked_cash=Decimal(50.00),
        cash_balance=Decimal(100.00),
        symbol=Holdings.CASH_SYMBOL,
        last_update_time=now,
    )

    security = SecurityFactory.create()

    HoldingsFactory.create(  # Security holdings
        account_id=client.account_id,
        client_id=client.client_id,
        available_security=Decimal(50.00),
        locked_security=Decimal(50.00),
        security_balance=Decimal(100.00),
        symbol=security.symbol,
        last_update_time=now,
    )

    return client
