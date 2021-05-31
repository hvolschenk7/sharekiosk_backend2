from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from sharekiosk_backend.conftest import wait_for_element_appears
from .factories import TransactionFactory, AccountFactory, PositionFactory
from ..models import Transaction, Account, Position
from ..views import AccountListView, TransactionsListView, PositionListView
from ...core import utils


class TestAccountListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get("/registry/accounts/")
            request.user = logged_in_user
            AccountListView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Account)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_account", content_type=content_type)
        )
        request = rf.get("/registry/accounts/", follow=False)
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

        with wait_for_element_appears(
            admin_browser, "//div[text()='No data to display']", timeout=5
        ):
            # Success if no timeout occurs
            pass

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_get_shows_accounts_for_all_clients(
        self, live_server, admin_browser, request
    ):
        now = timezone.now()

        account_x = AccountFactory.create(last_update_time=now - timedelta(days=4))
        request.addfinalizer(account_x.client.delete)
        request.addfinalizer(account_x.delete)

        account_y = AccountFactory.create(last_update_time=now - timedelta(days=2))
        request.addfinalizer(account_y.client.delete)
        request.addfinalizer(account_y.delete)

        # Match expected ordering
        expected_rows = sorted(
            [
                f"{account_x.id} {utils.round_decimal(account_x.balance, decimals=2)}",
                f"{account_y.id} {utils.round_decimal(account_y.balance, decimals=2)}",
            ]
        )

        admin_browser.get(f"{live_server.url}/registry/accounts/")
        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ) as table:

            table_rows = table.find_elements_by_tag_name("tr")

            for idx, expected_row in enumerate(expected_rows):
                # Skip over header
                assert table_rows[idx + 1].text.startswith(expected_row)


class TestPositionListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get("/registry/positions/")
            request.user = logged_in_user
            PositionListView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Position)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_position", content_type=content_type)
        )
        request = rf.get("/registry/positions/", follow=False)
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
        with wait_for_element_appears(
            admin_browser, "//div[text()='No data to display']", timeout=5
        ):
            # Success if no timeout occurs
            pass

    @pytest.mark.webtest
    @pytest.mark.skip("This test is flaky when run as part of the main suite")
    def test_get_shows_positions_for_all_clients(
        self, live_server, admin_browser, request
    ):
        now = timezone.now()

        account_x = AccountFactory.create()
        position_x = PositionFactory.create(
            symbol="XAA",
            account_id=account_x.id,
            last_update_time=now - timedelta(days=5),
        )
        request.addfinalizer(account_x.client.delete)
        request.addfinalizer(account_x.delete)
        request.addfinalizer(account_x.positions.all().delete)

        account_y = AccountFactory.create()
        position_y = PositionFactory.create(
            symbol="YAA",
            account_id=account_y.id,
            last_update_time=now - timedelta(days=3),
        )
        request.addfinalizer(account_y.client.delete)
        request.addfinalizer(account_y.delete)
        request.addfinalizer(account_y.positions.all().delete)

        # Match expected ordering
        expected_rows = sorted(
            [
                f"{account_x.id} {position_x.symbol}",
                f"{account_y.id} {position_y.symbol}",
            ]
        )

        admin_browser.get(f"{live_server.url}/registry/positions/")
        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ) as table:
            table_rows = table.find_elements_by_tag_name("tr")

            for idx, expected_row in enumerate(expected_rows):
                # Skip over header
                assert table_rows[idx + 1].text.startswith(expected_row)


class TestTransactionsListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get("/registry/transactions/")
            request.user = logged_in_user
            TransactionsListView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Transaction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_transaction", content_type=content_type
            )
        )
        request = rf.get("/registry/transactions/", follow=False)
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
        with wait_for_element_appears(
            admin_browser, "//div[text()='No data to display']", timeout=5
        ):
            # Success if no timeout occurs
            pass

    @pytest.mark.webtest
    def test_get_shows_transactions_for_all_clients(
        self, live_server, admin_browser, request
    ):
        now = timezone.now()

        account_x = AccountFactory.create()
        security_x = TransactionFactory.create(
            symbol="XAA", account_id=account_x.id, date=now - timedelta(days=5)
        )

        cash_x = TransactionFactory(
            symbol="Cash", account_id=account_x.id, date=now - timedelta(days=4)
        )

        request.addfinalizer(account_x.client.delete)
        request.addfinalizer(account_x.delete)
        request.addfinalizer(account_x.transactions.all().delete)
        request.addfinalizer(cash_x.delete)

        account_y = AccountFactory.create()
        security_y = TransactionFactory.create(
            symbol="YAA", account_id=account_y.id, date=now - timedelta(days=3)
        )

        cash_y = TransactionFactory.create(
            symbol="Cash", account_id=account_y.id, date=now - timedelta(days=2)
        )

        request.addfinalizer(account_y.client.delete)
        request.addfinalizer(account_y.delete)
        request.addfinalizer(account_y.transactions.all().delete)
        request.addfinalizer(cash_y.delete)

        admin_browser.get(f"{live_server.url}/registry/transactions/")
        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ) as table:

            table_rows = table.find_elements_by_tag_name("tr")

            assert table_rows[1].text.startswith(
                f"{account_y.id} {cash_y.trade_id} {cash_y.symbol}"
            )
            assert table_rows[2].text.startswith(
                f"{account_y.id} {security_y.trade_id} {security_y.symbol}"
            )
            assert table_rows[3].text.startswith(
                f"{account_x.id} {cash_x.trade_id} {cash_x.symbol}"
            )
            assert table_rows[4].text.startswith(
                f"{account_x.id} {security_x.trade_id} {security_x.symbol}"
            )
