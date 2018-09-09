from contextlib import contextmanager

import pytest
from django.conf import settings
from django.test import RequestFactory
from selenium.webdriver.support.expected_conditions import staleness_of
from selenium.webdriver.support.wait import WebDriverWait

from atrade_backend.users.tests.factories import UserFactory


@pytest.fixture(autouse=True)
def media_storage(settings, tmpdir):
    settings.MEDIA_ROOT = tmpdir.strpath


@pytest.fixture
def user() -> settings.AUTH_USER_MODEL:
    return UserFactory()


@pytest.fixture
def request_factory() -> RequestFactory:
    return RequestFactory()


@contextmanager
def wait_for_page_load(browser, timeout=30):
    old_page = browser.find_element_by_tag_name("html")
    WebDriverWait(browser, timeout).until(staleness_of(old_page))
    yield
