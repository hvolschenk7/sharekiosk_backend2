from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from atrade_backend.clients.tests.factories import IndividualClientFactory
from atrade_backend.conftest import wait_for_ajax
from .factories import HoldingsFactory, TransactionFactory
from ..models import Holdings, Transaction
from ..views import HoldingsView, TransactionsView


class TestHoldingsView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/registry/holdings/")
            request.user = logged_in_user
            HoldingsView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Holdings)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_holdings", content_type=content_type)
        )
        request = rf.get(f"/registry/holdings/", follow=False)
        request.user = logged_in_user
        response = HoldingsView.as_view()(request)

        assert response.status_code == 200
        assert response.template_name[0] == "registry/holdings.html"

    def test_get_context_data(self):
        # Check that search form has been injected and configured.
        context = HoldingsView().get_context_data()
        assert "filter_form" in context
        assert "filter_form_helper" in context

        assert context["filter_form_helper"].html5_required is True
        assert context["filter_form_helper"].form_show_labels is False

    @pytest.mark.webtest
    def test_get_empty_table(self, live_server, admin_browser):
        admin_browser.get(f"{live_server.url}/registry/holdings/")
        with wait_for_ajax(admin_browser, timeout=5):
            # We have at least two AJAX calls on this page (including one to check registry connection)

            with wait_for_ajax(admin_browser, timeout=5):
                admin_browser.find_element_by_xpath(
                    f"//div[text()='No data to display']"
                )

    @pytest.mark.webtest
    def test_get_shows_holdings_for_all_clients(self, live_server, admin_browser):
        now = timezone.now()

        client_x = IndividualClientFactory.create(account_id="XXX")
        security_x = HoldingsFactory.create(
            symbol="XAA",
            account_id=client_x.account_id,
            last_update_time=now - timedelta(days=5),
        )
        cash_x = HoldingsFactory(
            symbol=Holdings.CASH_SYMBOL,
            account_id=client_x.account_id,
            last_update_time=now - timedelta(days=4),
        )

        client_y = IndividualClientFactory.create(account_id="YYY")
        security_y = HoldingsFactory.create(
            symbol="YAA",
            account_id=client_y.account_id,
            last_update_time=now - timedelta(days=3),
        )
        cash_y = HoldingsFactory(
            symbol=Holdings.CASH_SYMBOL,
            account_id=client_y.account_id,
            last_update_time=now - timedelta(days=2),
        )

        admin_browser.get(f"{live_server.url}/registry/holdings/")
        with wait_for_ajax(admin_browser, timeout=5):
            # We have at least two AJAX calls on this page (including one to check registry connection)

            with wait_for_ajax(admin_browser, timeout=5):
                table = admin_browser.find_element_by_xpath(
                    f"//table[@class='table text-nowrap']"
                )
                table_rows = table.find_elements_by_tag_name("tr")

                assert table_rows[1].text.startswith(
                    f"{client_y.account_id} {cash_y.symbol}"
                )
                assert table_rows[2].text.startswith(
                    f"{client_y.account_id} {security_y.symbol}"
                )
                assert table_rows[3].text.startswith(
                    f"{client_x.account_id} {cash_x.symbol}"
                )
                assert table_rows[4].text.startswith(
                    f"{client_x.account_id} {security_x.symbol}"
                )


class TestTransactionsView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/registry/transactions/")
            request.user = logged_in_user
            TransactionsView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Transaction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_transaction", content_type=content_type)
        )
        request = rf.get(f"/registry/transactions/", follow=False)
        request.user = logged_in_user
        response = TransactionsView.as_view()(request)

        assert response.status_code == 200
        assert response.template_name[0] == "registry/transactions.html"

    def test_get_context_data(self):
        # Check that search form has been injected and configured.
        context = TransactionsView().get_context_data()
        assert "filter_form" in context
        assert "filter_form_helper" in context

        assert context["filter_form_helper"].html5_required is True
        assert context["filter_form_helper"].form_show_labels is False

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

        client_x = IndividualClientFactory.create(account_id="XXX")
        security_x = TransactionFactory.create(
            symbol="XAA",
            account_id=client_x.account_id,
            date=now - timedelta(days=5),
        )
        cash_x = TransactionFactory(
            symbol=Transaction.CASH_SYMBOL,
            account_id=client_x.account_id,
            date=now - timedelta(days=4),
        )

        client_y = IndividualClientFactory.create(account_id="YYY")
        security_y = TransactionFactory.create(
            symbol="YAA",
            account_id=client_y.account_id,
            date=now - timedelta(days=3),
        )
        cash_y = TransactionFactory.create(
            symbol=Transaction.CASH_SYMBOL,
            account_id=client_y.account_id,
            date=now - timedelta(days=2),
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
