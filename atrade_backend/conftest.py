from contextlib import contextmanager

import dramatiq
import pytest
from django.conf import settings
from pytest_socket import socket_allow_hosts
from selenium.webdriver.support.expected_conditions import staleness_of
from selenium.webdriver.support.wait import WebDriverWait

from atrade_backend.registry.signals import update_registry_client_record
from .users.tests.factories import UserFactory
from django.db.models.signals import post_save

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


@pytest.fixture(autouse=True)
def media_storage(settings, tmpdir):
    settings.MEDIA_ROOT = tmpdir.strpath


@pytest.fixture
def user() -> settings.AUTH_USER_MODEL:
    return UserFactory()


@contextmanager
def wait_for_page_load(browser, timeout=15):
    """
    Used in Selenium tests to ensure that page load has been completed.
    :param browser: The Selenium webdriver instance to use.
    :param timeout: Maximum wait time before exception is raised.
    :return:
    """
    old_page = browser.find_element_by_tag_name("html")
    WebDriverWait(browser, timeout).until(staleness_of(old_page))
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


@pytest.fixture
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():

        # Populate test database with basic initial configuration
        call_command("loaddata", "identifier_type.json")
        call_command("loaddata", "client_group.json")
        call_command("loaddata", "bank.json")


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
