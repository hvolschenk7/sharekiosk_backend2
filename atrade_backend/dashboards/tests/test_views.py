import json
from datetime import timedelta

import pytest
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.utils import timezone

from ...clients.tests.factories import (
    IndividualClientFactory,
    IdentifierTypeFixtureFactory,
)
from ...conftest import wait_for_ajax
from ...dashboards.views import (
    OverviewView,
    SimpleChartView,
    StatsView,
    FicaComplianceChartView,
    ClientGroupChartView,
)
from ...clients.models import Client, ClientGroup


class TestOverviewView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/dashboard/")
            request.user = logged_in_user
            OverviewView.as_view()(request)

    def test_get_authorized_view(self, rf, authenticated_browser, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = rf.get(f"/dashboard/")
        request.user = logged_in_user
        response = OverviewView.as_view()(request)
        assert response.status_code == 200

    @pytest.mark.webtest
    def test_ui_view(self, live_server, admin_browser, client_group_fixtures):
        IndividualClientFactory.create_batch(
            3, client_group=ClientGroup.objects.get(name="Regular")
        )  # Three clients registered today

        IndividualClientFactory.create(
            start=timezone.now() - timedelta(days=100),
            client_group=ClientGroup.objects.get(name="Private"),
        )  # One client registered 100 days ago.

        admin_browser.get(f"{live_server.url}/dashboards/")

        with wait_for_ajax(admin_browser, timeout=5):
            # Shows 'total clients' statcard
            admin_browser.find_element_by_xpath(
                f"//span[contains(text(), 'Total Clients')]"
            )

            # Shows correct total number of clients
            admin_browser.find_element_by_xpath(
                f"//div[@id='client_stats']//h3[@class='statcard-number']//span[contains(text(),'4')]"
            )

            # Shows correct total client increase percentage
            admin_browser.find_element_by_xpath(
                f"//div[@id='client_stats']//h3[@class='statcard-number']//small[contains(text(),'300.00%')]"
            )

            # Shows 'new clients' statcard
            admin_browser.find_element_by_xpath(
                f"//span[contains(text(), 'New Clients')]"
            )

            # Shows correct number of new clients
            admin_browser.find_element_by_xpath(
                f"//div[@id='signup_stats']//h3[@class='statcard-number']//span[contains(text(),'3')]"
            )

            # Shows correct new client increase percentage
            admin_browser.find_element_by_xpath(
                f"//div[@id='signup_stats']//h3[@class='statcard-number']//small[contains(text(),'300.00%')]"
            )

            # Shows 'client groups' doughnut chart
            admin_browser.find_element_by_xpath(
                f"//span[contains(text(),'Client groups')]"
            )

            # Shows correct labels for 'client groups' doughnut chart
            admin_browser.find_element_by_xpath(
                f"//h6[contains(text(),'Regular, Private')]"
            )

            # Shows 'fica' doughnut chart
            admin_browser.find_element_by_xpath(f"//span[contains(text(),'FICA')]")

            # Shows correct labels for 'fica' doughnut chart
            admin_browser.find_element_by_xpath(
                f"//h6[contains(text(),'Compliant, Non-Compliant')]"
            )


class TestSimpleChartView:
    class ChartTest(SimpleChartView):
        def get_labels(self,):
            return ["l1", "l2", "l3"]

        def get_data(self):
            return [[1, 2, 3], [4, 5, 6]]

        def get_providers(self):
            return ["provider_one", "provider_two"]

    def test_get_datasets(self):
        test_view = self.ChartTest()
        assert test_view.get_datasets() == [
            {"data": [1, 2, 3], "label": "provider_one", "name": "provider_one"},
            {"data": [4, 5, 6], "label": "provider_two", "name": "provider_two"},
        ]

    def test_get(self, rf):
        test_view = self.ChartTest()
        assert (
            str.encode(json.dumps(test_view.get_labels())) in test_view.get(rf).content
        )
        assert (
            str.encode(json.dumps(test_view.get_datasets()))
            in test_view.get(rf).content
        )


class TestStatsView:
    class ClientStatsView(StatsView):
        class Meta:
            model = Client
            date_field_name = "start"

    def test_start_date_setter(self):
        test_view = self.ClientStatsView()
        date = timezone.now()
        test_view.start_date = date
        assert test_view.start_date == date

        # Should raise exception if we try to set another date.
        with pytest.raises(Exception):
            test_view.start_date = timezone.now()

    def test_start_date_setter_none(self):
        test_view = self.ClientStatsView()
        test_view.start_date = None
        assert test_view.start_date is None

        # Should raise exception if we try to set another date.
        with pytest.raises(Exception):
            test_view.start_date = timezone.now()

    def test_previous_period_start_date_setter(self):
        test_view = self.ClientStatsView()
        date = timezone.now()
        test_view.previous_period_start_date = date
        assert test_view.previous_period_start_date == date

        # Should raise exception if we try to set another date.
        with pytest.raises(Exception):
            test_view.previous_period_start_date = timezone.now()

    def test_previous_period_start_date_setter_none(self):
        test_view = self.ClientStatsView()
        test_view.previous_period_start_date = None
        assert test_view.previous_period_start_date is None

        # Should raise exception if we try to set another date.
        with pytest.raises(Exception):
            test_view.previous_period_start_date = timezone.now()

    def tests_count_all(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(2)
        test_view = self.ClientStatsView()
        assert test_view.count_all == 2

    def test_count_before_period(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create()
        IndividualClientFactory.create(start=timezone.now() - timedelta(days=5))
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=1)

        assert test_view.count_before_period == 1

    def test_count_period(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            2,
            start=timezone.now()
        )
        IndividualClientFactory.create(start=timezone.now() - timedelta(days=5))
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=1)

        assert test_view.count_period == 2

    def test_count_previous_period(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            2,
            start=timezone.now()
        )
        IndividualClientFactory.create(start=timezone.now() - timedelta(days=7))
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=5)
        test_view.previous_period_start_date = timezone.now() - timedelta(days=10)

        assert test_view.count_previous_period == 1

    def test_change_percentage_period(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            2,
            start=timezone.now()
        )
        IndividualClientFactory.create_batch(
            1, start=timezone.now() - timedelta(days=7)
        )
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=5)
        test_view.previous_period_start_date = timezone.now() - timedelta(days=10)

        assert test_view.change_percentage == 200.0

    def test_change_percentage_total(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            1,
            start=timezone.now()
        )
        IndividualClientFactory.create_batch(
            2, start=timezone.now() - timedelta(days=7)
        )
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=5)

        assert test_view.change_percentage == 50.0

    def test_data_period(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            3,
            start=timezone.now()
        )
        IndividualClientFactory.create_batch(
            2, start=timezone.now() - timedelta(days=7)
        )
        IndividualClientFactory.create_batch(
            1, start=timezone.now() - timedelta(days=14)
        )
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=10)
        test_view.previous_period_start_date = timezone.now() - timedelta(days=20)

        assert test_view.data == [2, 3]

    def test_data_total(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            3,
            start=timezone.now()
        )
        IndividualClientFactory.create_batch(
            2, start=timezone.now() - timedelta(days=7)
        )
        IndividualClientFactory.create_batch(
            1, start=timezone.now() - timedelta(days=14)
        )
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=10)

        assert test_view.data == [3, 6]

    def test_get_data(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            3,
            start=timezone.now()
        )
        IndividualClientFactory.create_batch(
            2, start=timezone.now() - timedelta(days=7)
        )
        IndividualClientFactory.create_batch(
            1, start=timezone.now() - timedelta(days=14)
        )
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=10)

        assert test_view.data == [3, 6]
        assert test_view.get_data() == [[3, 6]]

    def test_get_labels(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            3,
            start=timezone.now()
        )
        IndividualClientFactory.create_batch(
            2, start=timezone.now() - timedelta(days=7)
        )
        IndividualClientFactory.create_batch(
            1, start=timezone.now() - timedelta(days=14)
        )
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=21)

        assert test_view.get_labels() == [0, 1, 2]

    def test_get_context_data(self):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(3)
        IndividualClientFactory.create_batch(
            2, start=timezone.now() - timedelta(days=7)
        )
        IndividualClientFactory.create_batch(
            1, start=timezone.now() - timedelta(days=14)
        )
        test_view = self.ClientStatsView()
        test_view.start_date = timezone.now() - timedelta(days=21)

        context = test_view.get_context_data()
        assert context["count"] == test_view.count_all
        assert context["change"] == test_view.change_percentage
        assert (
            test_view.get_context_data(compare="compare")["count"]
            == test_view.count_period
        )

    def test_get_providers(self):
        assert self.ClientStatsView().get_providers() == ["Client"]

    def test_get(self, rf):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(3)
        IndividualClientFactory.create_batch(
            2, start=timezone.now() - timedelta(days=7)
        )
        IndividualClientFactory.create_batch(
            1, start=timezone.now() - timedelta(days=14)
        )
        test_view = self.ClientStatsView()

        response = test_view.get(rf, period_days=10)
        context = test_view.get_context_data()

        assert response.status_code == 200
        assert context["count"] == 6
        assert context["change"] == 500.0


class TestFicaComplianceChartView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/fica_chart/")
            request.user = logged_in_user
            FicaComplianceChartView.as_view()(request)

    def test_get_authorized_view(self, rf, authenticated_browser, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = rf.get(f"/fica_chart/")
        request.user = logged_in_user
        response = FicaComplianceChartView.as_view()(request)
        assert response.status_code == 200

    def test_get(self, rf, admin_user):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            2, juristic_person_individual__fica_compliant=True
        )
        IndividualClientFactory.create_batch(
            1, juristic_person_individual__fica_compliant=False
        )
        test_view = FicaComplianceChartView()

        test_view.get(rf)
        context = test_view.get_context_data()
        assert context["datasets"][0]["data"][0] == 2  # FICA compliant
        assert context["labels"][0] == "Compliant"

        assert context["datasets"][0]["data"][1] == 1  # Not FICA compliant
        assert context["labels"][1] == "Non-Compliant"

        assert context["datasets"][0]["label"] == "FICA"


class TestClientGroupChartView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/client_group_chart/")
            request.user = logged_in_user
            ClientGroupChartView.as_view()(request)

    def test_get_authorized_view(self, rf, authenticated_browser, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )

        request = rf.get(f"/client_group_chart/")
        request.user = logged_in_user
        response = ClientGroupChartView.as_view()(request)
        assert response.status_code == 200

    def test_get(self, rf, admin_user, client_group_fixtures):
        IdentifierTypeFixtureFactory.create(index=2)
        IndividualClientFactory.create_batch(
            2, client_group=ClientGroup.objects.get(name="Regular")
        )
        IndividualClientFactory.create(
            client_group=ClientGroup.objects.get(name="Private")
        )
        test_view = ClientGroupChartView()

        test_view.get(rf)
        context = test_view.get_context_data()
        assert context["datasets"][0]["data"][0] == 2  # Regular clients
        assert context["labels"][0] == "Regular"

        assert context["datasets"][0]["data"][1] == 1  # Private clients
        assert context["labels"][1] == "Private"

        assert context["datasets"][0]["label"] == "Client groups"
