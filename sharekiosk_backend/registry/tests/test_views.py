from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from sharekiosk_backend.clients.tests.factories import IndividualClientFactory
from sharekiosk_backend.conftest import wait_for_ajax
from .factories import TransactionFactory, AccountFactory, PositionFactory
from ..models import Transaction, Account, Position
from ..views import AccountListView, TransactionsListView, PositionListView
from ...core import utils


class TestAccountListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/registry/accounts/")
            request.user = logged_in_user
            AccountListView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Account)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_account", content_type=content_type)
        )
        request = rf.get(f"/registry/accounts/", follow=False)
        request.user = logged_in_user
        response = AccountListView.as_view()(request)

        assert response.status_code == 200
        assert response.template_name[0] == "registry/registry_list.html"

    def test_get_context_data(self):
        # Check that search form has been injected and configured.
        context = AccountListView().get_context_data()
        assert "filter" in context
        assert "helper" in context

        assert context["helper"].html5_required is True
        assert context["helper"].form_show_labels is False

    @pytest.mark.webtest
    def test_get_empty_table(self, live_server, admin_browser):
        admin_browser.get(f"{live_server.url}/registry/accounts/")
        with wait_for_ajax(admin_browser, timeout=5):
            # We have at least two AJAX calls on this page (including one to check registry connection)

            with wait_for_ajax(admin_browser, timeout=5):
                admin_browser.find_element_by_xpath(
                    f"//div[text()='No data to display']"
                )

    @pytest.mark.webtest
    def test_get_shows_accounts_for_all_clients(self, live_server, admin_browser):
        now = timezone.now()

        client_x = IndividualClientFactory.create()
        cash_x = AccountFactory(
            account_id=client_x.account_id, last_update_time=now - timedelta(days=4)
        )

        client_y = IndividualClientFactory.create()
        cash_y = AccountFactory(
            account_id=client_y.account_id, last_update_time=now - timedelta(days=2)
        )

        # Match expected ordering
        expected_rows = sorted(
            [
                f"{client_x.account_id} {utils.round_decimal(cash_x.balance, decimals=2)}",
                f"{client_y.account_id} {utils.round_decimal(cash_y.balance, decimals=2)}",
            ]
        )

        admin_browser.get(f"{live_server.url}/registry/accounts/")
        with wait_for_ajax(admin_browser, timeout=5):
            # We have at least two AJAX calls on this page (including one to check registry connection)

            with wait_for_ajax(admin_browser, timeout=5):
                table = admin_browser.find_element_by_xpath(
                    f"//table[@class='table text-nowrap']"
                )
                table_rows = table.find_elements_by_tag_name("tr")

                for idx, expected_row in enumerate(expected_rows):
                    # Skip over header
                    assert table_rows[idx + 1].text.startswith(expected_row)


class TestPositionListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/registry/positions/")
            request.user = logged_in_user
            PositionListView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Position)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_position", content_type=content_type)
        )
        request = rf.get(f"/registry/positions/", follow=False)
        request.user = logged_in_user
        response = PositionListView.as_view()(request)

        assert response.status_code == 200
        assert response.template_name[0] == "registry/registry_list.html"

    def test_get_context_data(self):
        # Check that search form has been injected and configured.
        context = PositionListView().get_context_data()
        assert "filter" in context
        assert "helper" in context

        assert context["helper"].html5_required is True
        assert context["helper"].form_show_labels is False

    @pytest.mark.webtest
    def test_get_empty_table(self, live_server, admin_browser):
        admin_browser.get(f"{live_server.url}/registry/positions/")
        with wait_for_ajax(admin_browser, timeout=5):
            # We have at least two AJAX calls on this page (including one to check registry connection)

            with wait_for_ajax(admin_browser, timeout=5):
                admin_browser.find_element_by_xpath(
                    f"//div[text()='No data to display']"
                )

    @pytest.mark.webtest
    def test_get_shows_positions_for_all_clients(self, live_server, admin_browser):
        now = timezone.now()

        client_x = IndividualClientFactory.create()
        security_x = PositionFactory.create(
            symbol="XAA",
            account_id=client_x.account_id,
            last_update_time=now - timedelta(days=5),
        )

        client_y = IndividualClientFactory.create()
        security_y = PositionFactory.create(
            symbol="YAA",
            account_id=client_y.account_id,
            last_update_time=now - timedelta(days=3),
        )

        # Match expected ordering
        expected_rows = sorted(
            [
                f"{client_x.account_id} {security_x.symbol}",
                f"{client_y.account_id} {security_y.symbol}",
            ]
        )

        admin_browser.get(f"{live_server.url}/registry/positions/")
        with wait_for_ajax(admin_browser, timeout=5):
            # We have at least two AJAX calls on this page (including one to check registry connection)

            with wait_for_ajax(admin_browser, timeout=5):
                table = admin_browser.find_element_by_xpath(
                    f"//table[@class='table text-nowrap']"
                )
                table_rows = table.find_elements_by_tag_name("tr")

                for idx, expected_row in enumerate(expected_rows):
                    # Skip over header
                    assert table_rows[idx + 1].text.startswith(expected_row)


class TestTransactionsListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/registry/transactions/")
            request.user = logged_in_user
            TransactionsListView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Transaction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_transaction", content_type=content_type
            )
        )
        request = rf.get(f"/registry/transactions/", follow=False)
        request.user = logged_in_user
        response = TransactionsListView.as_view()(request)

        assert response.status_code == 200
        assert response.template_name[0] == "registry/transactions_list.html"

    def test_get_context_data(self):
        # Check that search form has been injected and configured.
        context = TransactionsListView().get_context_data()
        assert "filter" in context
        assert "helper" in context

        assert context["helper"].html5_required is True
        assert context["helper"].form_show_labels is False

    @pytest.mark.webtest
    def test_get_empty_table(self, live_server, admin_browser):
        admin_browser.get(f"{live_server.url}/registry/transactions/")
        with wait_for_ajax(admin_browser, timeout=5):
            # We have at least two AJAX calls on this page (including one to check registry connection)

            with wait_for_ajax(admin_browser, timeout=5):
                admin_browser.find_element_by_xpath(
                    f"//div[text()='No data to display']"
                )

    @pytest.mark.webtest
    def test_get_shows_transactions_for_all_clients(self, live_server, admin_browser):
        now = timezone.now()

        client_x = IndividualClientFactory.create(account_id="123")
        security_x = TransactionFactory.create(
            symbol="XAA", account_id=client_x.account_id, date=now - timedelta(days=5)
        )
        cash_x = TransactionFactory(
            symbol="Cash", account_id=client_x.account_id, date=now - timedelta(days=4)
        )

        client_y = IndividualClientFactory.create(account_id="456")
        security_y = TransactionFactory.create(
            symbol="YAA", account_id=client_y.account_id, date=now - timedelta(days=3)
        )
        cash_y = TransactionFactory.create(
            symbol="Cash", account_id=client_y.account_id, date=now - timedelta(days=2)
        )

        admin_browser.get(f"{live_server.url}/registry/transactions/")
        with wait_for_ajax(admin_browser, timeout=5):
            # We have at least two AJAX calls on this page (including one to check registry connection)

            with wait_for_ajax(admin_browser, timeout=5):
                table = admin_browser.find_element_by_xpath(
                    f"//table[@class='table text-nowrap']"
                )
                table_rows = table.find_elements_by_tag_name("tr")

                assert table_rows[1].text.startswith(
                    f"{client_y.account_id} {cash_y.trade_id} {cash_y.symbol}"
                )
                assert table_rows[2].text.startswith(
                    f"{client_y.account_id} {security_y.trade_id} {security_y.symbol}"
                )
                assert table_rows[3].text.startswith(
                    f"{client_x.account_id} {cash_x.trade_id} {cash_x.symbol}"
                )
                assert table_rows[4].text.startswith(
                    f"{client_x.account_id} {security_x.trade_id} {security_x.symbol}"
                )
