from collections import OrderedDict
from decimal import Decimal
from unittest import mock

import pytest
import uuid
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.utils.encoding import force_text
from django.views import View
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.keys import Keys

from sharekiosk_backend.brokers.tests.factories import RepresentativeIDFactory
from sharekiosk_backend.market.tests.factories import SecurityFactory
from sharekiosk_backend.registry.tests.factories import PositionFactory, AccountFactory
from ...comments.models import WorkflowComment
from ...conftest import wait_for_element_appears, wait_for_element_disappears
from ...clients import views
from ...clients.tests.factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
    IndividualFactory,
    ContactFactory,
    CompanyFactory,
    TrustFactory,
    CashInstructionFactory,
    MarketOrderFactory,
)
from ...clients.forms import (
    ClientForm,
    IndividualForm,
    IndividualClientForm,
    CompanyClientForm,
    AlternateContactForm,
)
from ...clients.models import (
    Client,
    AlternateContact,
    Document,
    CashInstruction,
    MarketOrder,
)
from ...clients.views import (
    ClientView,
    ClientCreateView,
    ClientListView,
    ClientDetailView,
    ClientUpdateView,
    DocumentView,
    WorkflowView,
    ClientAutoCompleteView,
    ClientAccountIDRedirectView,
    CashInstructionCreateView,
    CashInstructionClientListView,
    CashInstructionUpdateView,
    CashInstructionListView,
    MarketOrderCreateView,
    MarketOrderUpdateView,
    MarketOrderClientListView,
    MarketOrderDetailView,
)
from ...core.views import NestedFormView


def test_get_client_type_options():
    options = views._get_client_type_options()

    assert "individual" in options
    assert options["individual"] == "Individual"

    assert "company" in options
    assert options["company"] == "Company"


def test_remove_alternate_contact_if_empty():
    alternate_contact_data = {
        "alternate_contact-name": "",
        "alternate_contact-email": "",
        "alternate_contact-address": "",
        "alternate_contact-phone": "",
        "alternate_contact-relationship": "",
    }

    forms = {"alternate_contact": AlternateContactForm(data=alternate_contact_data)}

    assert "alternate_contact" not in views._remove_alternate_contact_form_if_empty(
        forms
    )


def test_delete_alternate_contact_instance_if_empty():
    with pytest.raises(AlternateContact.DoesNotExist):
        client = IndividualClientFactory.create()
        alternate_contact_id = client.juristic_person.contact.alternate_contact.id
        forms = {"client": IndividualClientForm(instance=client)}

        # Check that alternate contact exists
        assert AlternateContact.objects.get(id=alternate_contact_id)

        views._delete_alternate_contact_instance_if_empty(forms)

        # Make sure reference is removed
        client = Client.objects.get(id=client.id)
        assert client.juristic_person.contact.alternate_contact is None

        # Ensure that object was deleted
        assert AlternateContact.objects.get(id=alternate_contact_id)


def test_remove_alternate_contact_if_empty_not_empty():
    alternate_contact_data = {
        "alternate_contact-name": "Jane Doe",
        "alternate_contact-email": "",
        "alternate_contact-address": "",
        "alternate_contact-phone": "",
        "alternate_contact-relationship": "",
    }

    forms = {"alternate_contact": AlternateContactForm(data=alternate_contact_data)}

    assert "alternate_contact" in views._remove_alternate_contact_form_if_empty(forms)


@pytest.fixture
def test_view():
    class TestView(NestedFormView):
        model = Client
        nested_form_classes = OrderedDict(
            {"individual": (IndividualForm, ""), "client": (ClientForm, "")}
        )

    return TestView()


class TestNestedFormView:
    def test_success_message(self, test_view):
        assert test_view.success_message == "Client saved!"

    def test_error_message(self, test_view):
        assert (
            test_view.error_message
            == "Error saving Client - please review validation errors for details."
        )

    def test_create_messages(self):
        class TestView(ClientCreateView):
            model = Client
            nested_form_classes = OrderedDict(
                {"individual": (IndividualForm, ""), "client": (ClientForm, "")}
            )

        view = TestView()

        assert view.success_message == "Client created!"
        assert (
            view.error_message
            == "Error creating new Client - please review validation errors for details."
        )


class TestCashInstructionListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/clients/cash_instructions/", follow=False)
            request.user = logged_in_user
            CashInstructionListView.as_view()(request)

    def test_get_authorized_view(self, client, logged_in_user):
        content_type = ContentType.objects.get_for_model(CashInstruction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_cashinstruction", content_type=content_type
            )
        )
        response = client.get(f"/clients/cash_instructions/", follow=False)

        assert response.status_code == 200
        assert response.template_name[0] == "clients/cash_instruction_list.html"


class TestCashInstructionClientListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(
                f"/clients/cash_instructions/",
                follow=False,
                kwargs={"uuid": uuid.uuid4()},
            )
            request.user = logged_in_user
            CashInstructionClientListView.as_view()(request)

    def test_get_authorized_view(self, client, logged_in_user):
        account = AccountFactory.create()
        content_type = ContentType.objects.get_for_model(CashInstruction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_cashinstruction", content_type=content_type
            )
        )
        response = client.get(
            f"/clients/cash_instructions/{account.client.uuid}/", follow=False
        )

        assert response.status_code == 200
        assert response.template_name[0] == "clients/cash_instruction_client_list.html"

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_lists_instructions(
        self,
        live_server,
        admin_browser,
        client_individual_with_account_and_positions,
        request,
    ):
        new = CashInstructionFactory.create(
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(50.00),
            status=CashInstruction.STATUS_CHOICES.new,
        )
        pending = CashInstructionFactory.create(  # Pending instruction
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(100.00),
            status=CashInstruction.STATUS_CHOICES.pending,
        )
        processed = CashInstructionFactory.create(  # Processing instruction
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(10.00),
            status=CashInstruction.STATUS_CHOICES.processed,
        )

        request.addfinalizer(new.delete)
        request.addfinalizer(pending.delete)
        request.addfinalizer(processed.delete)

        admin_browser.get(f"{live_server.url}/clients/cash_instructions/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):

            # 'Cash instructions' nav link is active
            assert "active" in admin_browser.find_element_by_id(
                "cash_instructions"
            ).get_attribute("class")

            # Shows the three deposit instructions
            admin_browser.find_element_by_xpath(f"//td[contains(text(),'50.00')]")
            admin_browser.find_element_by_xpath(f"//td[contains(text(),'100.00')]")
            admin_browser.find_element_by_xpath(f"//td[contains(text(),'10.00')]")

            # Shows approve and cancel button for new instruction
            admin_browser.find_element_by_id(f"submit-approve-{new.id}")
            admin_browser.find_element_by_id(f"submit-cancel-{new.id}")

            # Shows 'new' and 'pending' counters with correct values
            assert admin_browser.find_element_by_id("new-badge").text == "1"
            assert admin_browser.find_element_by_id("pending-badge").text == "2"

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_lists_clicking_counters_shows_only_those_instructions(
        self,
        live_server,
        admin_browser,
        client_individual_with_account_and_positions,
        request,
    ):
        new = CashInstructionFactory.create(  # New instruction
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(50.00),
            status=CashInstruction.STATUS_CHOICES.new,
        )
        pending = CashInstructionFactory.create(  # Pending instruction
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(100.00),
            status=CashInstruction.STATUS_CHOICES.pending,
        )
        processed = CashInstructionFactory.create(  # Processing instruction
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(10.00),
            status=CashInstruction.STATUS_CHOICES.processed,
        )
        request.addfinalizer(new.delete)
        request.addfinalizer(pending.delete)
        request.addfinalizer(processed.delete)

        admin_browser.get(f"{live_server.url}/clients/cash_instructions/")

        admin_browser.find_element_by_id("new-badge").click()  # New badge click

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ) as table:

            assert len(table.find_elements_by_xpath(".//tbody/tr")) == 1

            admin_browser.find_element_by_id(
                "pending-badge"
            ).click()  # Pending badge click

            wait_for_element_disappears(
                admin_browser, "//table[@class='table text-nowrap']", timeout=5
            )

            with wait_for_element_appears(
                admin_browser, "//table[@class='table text-nowrap']", timeout=5
            ) as refreshed_table:

                assert len(refreshed_table.find_elements_by_xpath(".//tbody/tr")) == 2

    def test_get_404(self, rf, admin_user):
        with pytest.raises(Http404):
            request = rf.get(f"/clients/cash_instructions/", follow=False)
            request.user = admin_user
            CashInstructionClientListView.as_view()(request, uuid=uuid.uuid4())

    @pytest.mark.django_db
    def test_get_context_data_adds_client_to_context(self, rf, request):
        account = AccountFactory.create()
        request.addfinalizer(account.delete)

        test_view = CashInstructionClientListView()
        test_view.object_list = []
        test_view.client = account.client
        api_request = rf.get(
            "/clients/cash_instructions/", kwargs={"uuid": account.client.uuid}
        )
        test_view.request = api_request

        assert test_view.get_context_data()["object"] == account.client

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_new_instruction_button_if_not_authorized(
        self, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            proto_client = IndividualClientFactory.create()
            content_type = ContentType.objects.get_for_model(CashInstruction)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_cashinstruction", content_type=content_type
                )
            )
            authenticated_browser.get(
                f"{live_server.url}/clients/cash_instructions/{proto_client.uuid}/"
            )
            authenticated_browser.find_element_by_id("new-button")

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_get_authorized_view_shows_new_instruction_button_if_authorized_and_registry_approved(
        self, live_server, authenticated_browser, logged_in_user, request
    ):
        with mock.patch(
            "django_currentuser.middleware.get_current_user", return_value=None
        ):
            client = IndividualClientFactory.create(
                registry_sync_active=True,
                registry_status=Client.REGISTRY_STATUS_CHOICES.approved,
                juristic_person_individual__fica_compliant=True,
            )

        request.addfinalizer(client.delete)
        request.addfinalizer(client.account.delete)

        content_type = ContentType.objects.get_for_model(CashInstruction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_cashinstruction", content_type=content_type
            ),
            Permission.objects.get(
                codename="add_cashinstruction", content_type=content_type
            ),
        )
        authenticated_browser.get(
            f"{live_server.url}/clients/cash_instructions/{client.uuid}/"
        )
        authenticated_browser.find_element_by_id("new-button")

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_new_instruction_button_if_not_registry_approved(
        self, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            with mock.patch(
                "django_currentuser.middleware.get_current_user", return_value=None
            ):
                proto_client = IndividualClientFactory.create(
                    registry_sync_active=True,
                    registry_status=Client.REGISTRY_STATUS_CHOICES.pending,
                )

            content_type = ContentType.objects.get_for_model(CashInstruction)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_cashinstruction", content_type=content_type
                ),
                Permission.objects.get(
                    codename="add_cashinstruction", content_type=content_type
                ),
            )
            authenticated_browser.get(
                f"{live_server.url}/clients/cash_instructions/{proto_client.uuid}/"
            )
            authenticated_browser.find_element_by_id("new-button")

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_lists_instructions_and_shows_approve_and_cancel_buttons_for_new_and_pending_instructions(
        self,
        live_server,
        admin_browser,
        client_individual_with_account_and_positions,
        request,
    ):
        new = CashInstructionFactory.create(
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(50.00),
            status=CashInstruction.STATUS_CHOICES.new,
        )
        pending = CashInstructionFactory.create(
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(100.00),
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        processed = CashInstructionFactory.create(
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.withdraw,
            amount=Decimal(200.00),
            status=CashInstruction.STATUS_CHOICES.processed,
        )

        request.addfinalizer(new.delete)
        request.addfinalizer(pending.delete)
        request.addfinalizer(processed.delete)

        admin_browser.get(
            f"{live_server.url}/clients/cash_instructions/{client_individual_with_account_and_positions.uuid}/"
        )

        # 'Account' nav link is active
        assert "active" in admin_browser.find_element_by_xpath(
            "//div[contains(@class,'content')]//a[text()='Account']"
        ).get_attribute("class")

        # Shows the three instructions
        admin_browser.find_element_by_xpath(f"//td[contains(text(),'50.00')]")
        admin_browser.find_element_by_xpath(f"//td[contains(text(),'100.00')]")
        admin_browser.find_element_by_xpath(f"//td[contains(text(),'-200.00')]")

        # Shows approve and cancel button for new instruction
        admin_browser.find_element_by_id(f"submit-approve-{new.id}")
        admin_browser.find_element_by_id(f"submit-cancel-{new.id}")

        # Shows only cancel button for pending instruction
        try:
            # Does not show approve button for pending instruction
            admin_browser.find_element_by_id(f"submit-approve-{pending.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        admin_browser.find_element_by_id(f"submit-cancel-{pending.id}")

        try:
            # Does not show approve and cancel button for processed instruction
            admin_browser.find_element_by_id(f"submit-approve-{processed.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        try:
            admin_browser.find_element_by_id(f"submit-cancel-{processed.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_does_not_show_approve_and_cancel_buttons_if_not_authorized(
        self,
        live_server,
        authenticated_browser,
        logged_in_user,
        client_individual_with_account_and_positions,
        request,
    ):

        instruction_content_type = ContentType.objects.get_for_model(CashInstruction)
        client_content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_cashinstruction", content_type=instruction_content_type
            ),
            Permission.objects.get(
                codename="view_client", content_type=client_content_type
            ),
        )

        new = CashInstructionFactory.create(
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(50.00),
            status=CashInstruction.STATUS_CHOICES.new,
        )
        pending = CashInstructionFactory.create(
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(100.00),
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        request.addfinalizer(new.delete)
        request.addfinalizer(pending.delete)

        authenticated_browser.get(
            f"{live_server.url}/clients/cash_instructions/{client_individual_with_account_and_positions.uuid}/"
        )

        # 'Account' nav link is active
        assert "active" in authenticated_browser.find_element_by_xpath(
            "//div[contains(@class,'content')]//a[text()='Account']"
        ).get_attribute("class")

        # Shows the two deposit instructions
        authenticated_browser.find_element_by_xpath(f"//td[contains(text(),'50.00')]")
        authenticated_browser.find_element_by_xpath(f"//td[contains(text(),'100.00')]")

        # Does not show any approve or cancel buttons
        try:
            authenticated_browser.find_element_by_id(f"submit-approve-{new.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        try:
            authenticated_browser.find_element_by_id(f"submit-cancel-{new.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        try:
            authenticated_browser.find_element_by_id(f"submit-approve-{pending.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        try:
            authenticated_browser.find_element_by_id(f"submit-cancel-{pending.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass


class TestCashInstructionCreateView:
    def test_get_unauthorized(self, rf, logged_in_user, request):
        with pytest.raises(PermissionDenied):
            account = AccountFactory.create()

            request.addfinalizer(account.client.delete)
            request.addfinalizer(account.delete)

            request = rf.get(
                f"/clients/cash_instruction/create/",
                follow=False,
                kwargs={"uuid": account.client.uuid},
            )
            request.user = logged_in_user
            CashInstructionCreateView.as_view()(request)

    def test_get_authorized_add(self, client, logged_in_user, request):
        account = AccountFactory.create()

        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        content_type = ContentType.objects.get_for_model(CashInstruction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="add_cashinstruction", content_type=content_type
            )
        )
        response = client.get(
            f"/clients/cash_instruction/create/{account.client.uuid}/", follow=False
        )

        assert response.status_code == 200
        assert response.template_name[0] == "clients/cash_instruction_form.html"

    @pytest.mark.django_db
    def test_get_authorized_add_raises_exception_if_not_approved(
        self, client, logged_in_user, request
    ):
        with mock.patch(
            "django_currentuser.middleware.get_current_user", return_value=None
        ):
            proto_client = IndividualClientFactory.create(
                registry_sync_active=True,
                registry_status=Client.REGISTRY_STATUS_CHOICES.pending,
            )

        account = AccountFactory.create(client=proto_client)

        request.addfinalizer(proto_client.delete)
        request.addfinalizer(account.delete)

        content_type = ContentType.objects.get_for_model(CashInstruction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="add_cashinstruction", content_type=content_type
            )
        )
        response = client.get(
            f"/clients/cash_instruction/create/{proto_client.uuid}/", follow=False
        )

        assert response.status_code == 200
        assert response.template_name[0] == "clients/cash_instruction_form.html"


class TestCashInstructionUpdateView:
    def test_get_unauthorized(self, rf, logged_in_user):
        instruction = CashInstructionFactory.create(
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )
        with pytest.raises(PermissionDenied):
            request = rf.get(
                f"/clients/cash_instruction/update/{instruction.id}/{CashInstruction.STATUS_CHOICES.pending}/",
                follow=False,
            )
            request.user = logged_in_user
            CashInstructionUpdateView.as_view()(request)

    @pytest.mark.skip(
        "To test views that contain dramtiq tasks: call task directly in the view instead of using the .send() method"
    )
    def test_post_authorized_update_updates_status(
        self, transactional_db, broker, worker, client, logged_in_user
    ):
        instruction = CashInstructionFactory.create(
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )
        content_type = ContentType.objects.get_for_model(CashInstruction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_cashinstruction", content_type=content_type
            ),
            Permission.objects.get(
                codename="change_cashinstruction", content_type=content_type
            ),
        )

        response = client.post(
            f"/clients/cash_instruction/update/{instruction.id}/{CashInstruction.STATUS_CHOICES.pending}/",
            follow=True,
        )

        assert response.status_code == 200
        assert response.template_name[0] == "clients/cash_instruction_client_list.html"

        instruction.refresh_from_db()
        assert instruction.status == CashInstruction.STATUS_CHOICES.processed

    def test_post_only_allows_status_changes_for_pending_and_cancelled(
        self, client, logged_in_user
    ):
        instruction = CashInstructionFactory.create(
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )
        content_type = ContentType.objects.get_for_model(CashInstruction)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_cashinstruction", content_type=content_type
            ),
            Permission.objects.get(
                codename="change_cashinstruction", content_type=content_type
            ),
        )
        response = client.post(
            f"/clients/cash_instruction/update/{instruction.id}/{CashInstruction.STATUS_CHOICES.reconciled}/",
            follow=True,
        )

        assert response.status_code == 400  # Bad request status code

    def test_get_404(self, rf, admin_user):
        with pytest.raises(Http404):
            uuid_ = uuid.uuid4()
            request = rf.post(
                f"/clients/cash_instruction/update/{uuid_}/{CashInstruction.STATUS_CHOICES.pending}/",
                follow=False,
            )
            request.user = admin_user
            CashInstructionUpdateView.as_view()(
                request, id=uuid_, status=CashInstruction.STATUS_CHOICES.pending
            )

    def test_get_returns_405(self, rf, admin_user):
        uuid_ = uuid.uuid4()
        request = rf.get(
            f"/clients/cash_instruction/update/{uuid_}/{CashInstruction.STATUS_CHOICES.pending}/",
            follow=False,
        )
        request.user = admin_user
        response = CashInstructionUpdateView.as_view()(
            request, id=uuid_, status=CashInstruction.STATUS_CHOICES.pending
        )

        assert response.status_code == 405


class TestClientAccountIDRedirectView:
    def test_get_redirect_url_404(self, rf, logged_in_user):
        with pytest.raises(Http404):
            test_view = ClientAccountIDRedirectView()
            test_view.get_redirect_url(account_id="12345", view_name="detail")

    @pytest.mark.django_db
    def test_get_redirect_url(self, transactional_db, rf, logged_in_user):
        with mock.patch(
            "django_currentuser.middleware.get_current_user", return_value=None
        ):
            client = IndividualClientFactory.create(registry_sync_active=True)

        test_view = ClientAccountIDRedirectView()
        assert (
            test_view.get_redirect_url(account_id=client.account_id, view_name="detail")
            == f"/clients/{client.uuid}/"
        )


class TestClientAutoCompleteView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/clients/autocomplete/")
            request.user = logged_in_user
            ClientAutoCompleteView.as_view()(request)

    def test_get_authorized(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )
        request = rf.get(f"/clients/autocomplete/", follow=False)
        request.user = logged_in_user
        response = ClientAutoCompleteView.as_view()(request)

        assert response.status_code == 200

    def test_get_result_value(self):
        client = IndividualClientFactory.build()
        assert ClientAutoCompleteView().get_result_value(client) == str(client.uuid)

    def test_get_queryset_none(self):
        test_view = ClientAutoCompleteView()
        test_view.q = None

        assert len(test_view.get_queryset()) == 0

    def test_get_queryset_individual(self):
        test_view = ClientAutoCompleteView()

        contact = ContactFactory.create(first_name="w31rd", last_name="n@m3")
        individual = IndividualFactory.create(contact=contact)
        IndividualClientFactory.create(juristic_person_individual=individual)
        IndividualClientFactory.create_batch(2)

        test_view.q = "w3"  # Test first name
        assert list(test_view.get_queryset())[0].get_full_name().endswith("w31rd n@m3")

        test_view.q = "n@"  # Test last name
        assert list(test_view.get_queryset())[0].get_full_name().endswith("w31rd n@m3")

    def test_get_queryset_company(self):
        test_view = ClientAutoCompleteView()

        company = CompanyFactory.create(name="w31rd n@m3")
        CompanyClientFactory.create(juristic_person_company=company)
        CompanyClientFactory.create_batch(2)

        test_view.q = "w3"  # Test first name
        assert list(test_view.get_queryset())[0].get_full_name().endswith("w31rd n@m3")

    def test_get_queryset_trust(self):
        test_view = ClientAutoCompleteView()

        trust = TrustFactory.create(name="w31rd n@m3")
        TrustClientFactory.create(juristic_person_trust=trust)
        TrustClientFactory.create_batch(2)

        test_view.q = "w3"  # Test first name
        assert (
            list(test_view.get_queryset())[0]
            .get_full_name()
            .endswith("w31rd n@m3 Trust")
        )

    @pytest.mark.django_db
    def test_get_queryset_account_id(self, request):
        test_view = ClientAutoCompleteView()

        account = AccountFactory.create()
        accounts = AccountFactory.create_batch(5)

        for instance in [account] + accounts:
            request.addfinalizer(instance.delete)

        test_view.q = str(account.id)[:3]
        assert (
            list(test_view.get_queryset())[0]
            .get_full_name()
            .endswith(account.client.get_full_name())
        )


class TestClientView:
    def test_client_type_property_by_kwargs(self):
        class ClientTest(ClientView, View):
            kwargs = {"type": "company"}

        test_view = ClientTest()
        assert test_view.client_type == "company"

    def test_client_type_property_by_object(self, client_individual):
        class ClientTest(ClientView, View):
            kwargs = {}
            object = client_individual

        test_view = ClientTest()
        assert test_view.client_type == "individual"

    def test_form_class_property_by_kwargs(self):
        class ClientTest(ClientView, View):
            kwargs = {"type": "company"}

        test_view = ClientTest()
        assert test_view.form_class == CompanyClientForm

        test_view.kwargs["type"] = "individual"
        assert test_view.form_class == IndividualClientForm

    def test_form_class_property_by_object(self, client_individual, client_company):
        class ClientTest(ClientView, View):
            kwargs = {}
            object = client_individual

        test_view = ClientTest()
        assert test_view.form_class == IndividualClientForm

        test_view.object = client_company
        assert test_view.form_class == CompanyClientForm

    def test_get_context_data(self, rf):
        class ClientTest(ClientView, View):
            kwargs = {"type": "individual"}
            object = None

        test_view = ClientTest()
        request = rf.get("/clients/create/individual/")
        test_view.request = request

        context = test_view.get_context_data()
        assert "client_type" in context
        assert context["client_type"] == "individual"

    def test_get_form_kwargs(self, rf):
        class ClientTest(ClientView, View):
            pass

        data = {
            "postal-checkbox": "on",
            "residential_address-value_1": "test_value_1",
            "residential_address-value_2": "test_value_2",
        }

        test_view = ClientTest()
        request = rf.post("/clients/create/individual/", data=data)
        test_view.request = request

        kwargs = test_view.get_form_kwargs()
        assert kwargs["data"]["postal_address-value_1"] == "test_value_1"
        assert kwargs["data"]["postal_address-value_2"] == "test_value_2"


class TestClientDetailView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            individual = IndividualClientFactory.create()
            request = rf.get(f"/clients/{individual.uuid}/")
            request.user = logged_in_user
            ClientDetailView.as_view()(request, uuid=individual.uuid)

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_edit_button(
        self, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            content_type = ContentType.objects.get_for_model(Client)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_client", content_type=content_type
                )
            )
            authenticated_browser.get(
                f"{live_server.url}/clients/{IndividualClientFactory.create().uuid}/"
            )
            authenticated_browser.find_element_by_id("edit-button")

    @pytest.mark.webtest
    def test_get_authorized_change_shows_edit_button(
        self, live_server, authenticated_browser, logged_in_user
    ):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type),
            Permission.objects.get(codename="change_client", content_type=content_type),
        )
        authenticated_browser.get(
            f"{live_server.url}/clients/{IndividualClientFactory.create().uuid}/"
        )
        authenticated_browser.find_element_by_id("edit-button")

    @pytest.mark.webtest
    def test_ui_view(self, live_server, admin_browser):
        individual_client = IndividualClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/{individual_client.uuid}/")

        # Shows edit button
        admin_browser.find_element_by_id("edit-button")

        # Shows correct client
        admin_browser.find_element_by_xpath(
            f"//p[contains(text(), '{individual_client.juristic_person.identifier}')]"
        )

        # 'Overview' nav link is active
        assert "active" in admin_browser.find_element_by_xpath(
            "//a[text()='Overview']"
        ).get_attribute("class")


class TestClientListView:
    def test_get_context_data(self, rf):
        test_view = ClientListView()
        test_view.object_list = []
        request = rf.get("/clients/")
        test_view.request = request

        assert "client_types" in test_view.get_context_data()

    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/clients/")
            request.user = logged_in_user
            ClientDetailView.as_view()(
                request, uuid=IndividualClientFactory.create().uuid
            )

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_new_button(
        self, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            content_type = ContentType.objects.get_for_model(Client)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_client", content_type=content_type
                )
            )
            authenticated_browser.get(f"{live_server.url}/clients/")
            authenticated_browser.find_element_by_id("new-dropdown")

    @pytest.mark.webtest
    def test_get_authorized_add_shows_new_button(
        self, live_server, authenticated_browser, logged_in_user
    ):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type),
            Permission.objects.get(codename="add_client", content_type=content_type),
        )
        authenticated_browser.get(f"{live_server.url}/clients/")
        authenticated_browser.find_element_by_id("new-dropdown")

    @pytest.mark.webtest
    def test_ui_view(self, live_server, admin_browser):
        client_1 = IndividualClientFactory.create()
        client_2 = IndividualClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/")

        # 'Clients' nav link is active
        assert "active" in admin_browser.find_element_by_xpath(
            "//a[text()='Clients']"
        ).get_attribute("class")

        # Shows the two clients
        admin_browser.find_element_by_xpath(f"//a[text()='{client_1.get_full_name()}']")
        admin_browser.find_element_by_xpath(f"//a[text()='{client_2.get_full_name()}']")

        # Shows new button
        admin_browser.find_element_by_id("new-dropdown")

    @pytest.mark.webtest
    def test_ui_view_table_sorting_regression_1(self, live_server, admin_browser):
        IndividualClientFactory.create_batch(3)  # Create 3 random clients
        admin_browser.get(f"{live_server.url}/clients/")

        table_xpath = "//table[@class='table text-nowrap']"

        def check_column_sorting(col_name):
            link = admin_browser.find_element_by_xpath(f".//a[text()='{col_name}']")
            link.click()  # Initial sort

            # with wait_for_element_disappears(admin_browser, table_xpath, timeout=5):
            with wait_for_element_appears(
                admin_browser, table_xpath, timeout=5
            ) as table:

                client_ids = []
                for row in table.find_elements_by_xpath(".//tbody/tr"):
                    client_ids.append(row.find_elements_by_xpath(".//td")[0].text)

                assert len(client_ids) == 3

                link = admin_browser.find_element_by_xpath(f".//a[text()='{col_name}']")
                link.click()  # Subsequent sort to reverse order

                # with wait_for_element_disappears(admin_browser, table_xpath, timeout=5):
                with wait_for_element_appears(admin_browser, table_xpath, timeout=5):

                    client_ids.reverse()  # Order should be reversed.
                    idx = 0
                    for row in admin_browser.find_elements_by_css_selector("table"):
                        assert (
                            row.find_elements_by_tag_name("td")[0].text
                            == client_ids[idx]
                        )
                        idx += 1

        with wait_for_element_appears(admin_browser, table_xpath, timeout=5):
            # Initial page load

            for col_name in [
                # "Account ID",
                "Name",
                "ID",
                "Cell",
                "Email",
                "User",
                "Modified",
            ]:
                check_column_sorting(col_name)

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_search_first_name(self, live_server, admin_browser, request):
        client_1 = IndividualClientFactory.create()
        client_2 = IndividualClientFactory.create()
        request.addfinalizer(client_1.delete)
        request.addfinalizer(client_2.delete)

        admin_browser.get(f"{live_server.url}/clients/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):
            # Search by first name
            search_box = admin_browser.find_element_by_id("search-box")
            search_box.send_keys(
                client_1.juristic_person.contact.first_name, Keys.ENTER
            )

            with wait_for_element_disappears(
                admin_browser, f"//a[text()='{client_2.get_full_name()}']", timeout=5
            ):

                with wait_for_element_appears(
                    admin_browser,
                    f"//a[text()='{client_1.get_full_name()}']",
                    timeout=5,
                ):
                    # Success if no timeout occurs
                    pass

    @pytest.mark.webtest
    def test_search_last_name(self, live_server, admin_browser):
        client_1 = IndividualClientFactory.create()
        client_2 = IndividualClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):
            # Search by last name
            search_box = admin_browser.find_element_by_id("search-box")
            search_box.send_keys(client_1.juristic_person.contact.last_name, Keys.ENTER)

            with wait_for_element_disappears(
                admin_browser, f"//a[text()='{client_2.get_full_name()}']", timeout=5
            ):

                with wait_for_element_appears(
                    admin_browser,
                    f"//a[text()='{client_1.get_full_name()}']",
                    timeout=5,
                ):
                    # Success if no timeout occurs
                    pass

    @pytest.mark.webtest
    def test_search_cell_phone(self, live_server, admin_browser):
        client_1 = IndividualClientFactory.create()
        client_2 = IndividualClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):
            # Search by cell phone name
            search_box = admin_browser.find_element_by_id("search-box")
            search_box.send_keys(
                force_text(client_1.juristic_person.contact.cell_phone), Keys.ENTER
            )

            with wait_for_element_disappears(
                admin_browser, f"//a[text()='{client_2.get_full_name()}']", timeout=5
            ):
                with wait_for_element_appears(
                    admin_browser,
                    f"//a[text()='{client_1.get_full_name()}']",
                    timeout=5,
                ):
                    # Success if no timeout occurs
                    pass

    @pytest.mark.webtest
    def test_search_email(self, live_server, admin_browser):
        client_1 = IndividualClientFactory.create()
        client_2 = IndividualClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):
            # Search by email address
            search_box = admin_browser.find_element_by_id("search-box")
            search_box.send_keys(
                client_1.juristic_person.contact.email_address, Keys.ENTER
            )

            with wait_for_element_disappears(
                admin_browser, f"//a[text()='{client_2.get_full_name()}']", timeout=5
            ):
                with wait_for_element_appears(
                    admin_browser,
                    f"//a[text()='{client_1.get_full_name()}']",
                    timeout=5,
                ):
                    # Success if no timeout occurs
                    pass

    @pytest.mark.webtest
    def test_search_username(self, live_server, admin_browser):
        client_1 = IndividualClientFactory.create()
        client_2 = IndividualClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):
            # Search by username
            search_box = admin_browser.find_element_by_id("search-box")
            search_box.send_keys(client_1.user.username, Keys.ENTER)

            with wait_for_element_disappears(
                admin_browser, f"//a[text()='{client_2.get_full_name()}']", timeout=5
            ):
                with wait_for_element_appears(
                    admin_browser,
                    f"//a[text()='{client_1.get_full_name()}']",
                    timeout=5,
                ):
                    # Success if no timeout occurs
                    pass

    @pytest.mark.webtest
    def test_search_individual_id(self, live_server, admin_browser):
        client_1 = IndividualClientFactory.create()
        client_2 = IndividualClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):
            # Search by ID
            search_box = admin_browser.find_element_by_id("search-box")
            search_box.send_keys(client_1.juristic_person.identifier, Keys.ENTER)

            with wait_for_element_disappears(
                admin_browser, f"//a[text()='{client_2.get_full_name()}']", timeout=5
            ):
                with wait_for_element_appears(
                    admin_browser,
                    f"//a[text()='{client_1.get_full_name()}']",
                    timeout=5,
                ):
                    # Success if no timeout occurs
                    pass

    @pytest.mark.webtest
    def test_search_company_registration_number(self, live_server, admin_browser):
        client_1 = CompanyClientFactory.create()
        client_2 = CompanyClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):
            # Search by company registration
            search_box = admin_browser.find_element_by_id("search-box")
            search_box.send_keys(client_1.juristic_person.identifier, Keys.ENTER)

            with wait_for_element_disappears(
                admin_browser, f"//a[text()='{client_2.get_full_name()}']", timeout=5
            ):
                with wait_for_element_appears(
                    admin_browser,
                    f"//a[text()='{client_1.get_full_name()}']",
                    timeout=5,
                ):
                    # Success if no timeout occurs
                    pass

    @pytest.mark.webtest
    def test_search_trust_number(self, live_server, admin_browser):
        client_1 = TrustClientFactory.create()
        client_2 = TrustClientFactory.create()
        admin_browser.get(f"{live_server.url}/clients/")

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ):
            # Search by trust number
            search_box = admin_browser.find_element_by_id("search-box")
            search_box.send_keys(client_1.juristic_person.identifier, Keys.ENTER)

            with wait_for_element_disappears(
                admin_browser, f"//a[text()='{client_2.get_full_name()}']", timeout=5
            ):
                with wait_for_element_appears(
                    admin_browser,
                    f"//a[text()='{client_1.get_full_name()}']",
                    timeout=5,
                ):
                    # Success if no timeout occurs
                    pass


class TestClientCreateView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/clients/create/individual/", follow=False)
            request.user = logged_in_user
            ClientCreateView.as_view()(request)

    def test_get_authorized_add(self, client, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="add_client", content_type=content_type)
        )
        response = client.get(f"/clients/create/individual/", follow=False)

        assert response.status_code == 200
        assert response.template_name[0] == "clients/client_form.html"

    @pytest.mark.webtest
    def test_ui(self, live_server, admin_browser):
        admin_browser.get(f"{live_server.url}/clients/create/individual/")

        # Start date is read-only
        start_date = admin_browser.find_element_by_id("id_client-start")
        assert start_date.get_attribute("readonly")

        # User email address is copied from contact
        user_email = admin_browser.find_element_by_id("id_user-email")
        assert user_email.get_attribute("value") == ""

        contact_email = admin_browser.find_element_by_id("id_contact-email_address")
        contact_email.send_keys("john.doe@nowhere.com", Keys.TAB)

        assert user_email.get_attribute("value") == "john.doe@nowhere.com"

        # Date is copied from ID
        dob = admin_browser.find_element_by_id(
            "id_juristic_person_individual-date_of_birth"
        )
        assert dob.get_attribute("value") == ""

        # There is an issue with the below widget not updating during the test run for some reason.

        # id_ = admin_browser.find_element_by_id(
        #     "id_juristic_person_individual-identifier"
        # )
        # id_.send_keys("7703175014085", Keys.TAB)
        #
        # assert dob.get_attribute("value") == "1977-03-17"


class TestClientUpdateView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/clients/update/")
            request.user = logged_in_user
            ClientDetailView.as_view()(
                request, uuid=IndividualClientFactory.create().uuid
            )

    def test_get_authorized_change(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="change_client", content_type=content_type)
        )
        request = rf.get(f"/clients/update/", follow=False)
        request.user = logged_in_user
        response = ClientUpdateView.as_view()(
            request, uuid=IndividualClientFactory.create().uuid
        )

        assert response.status_code == 200
        assert response.template_name[0] == "clients/client_form.html"


class TestDocumentView:
    def test_get_doc_status_context(self, client_individual_with_docs):
        context = DocumentView.get_doc_status_context(client_individual_with_docs)

        assert context["has_docs"] is True
        assert context["outstanding_counter"] == 1
        assert context["unverified_counter"] == 1


class TestDocumentDetailView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):

            request = rf.get(f"/clients/documents/")
            request.user = logged_in_user
            ClientDetailView.as_view()(
                request, uuid=IndividualClientFactory.create().uuid
            )

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_edit_button(
        self, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            content_type = ContentType.objects.get_for_model(Document)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_document", content_type=content_type
                )
            )
            authenticated_browser.get(
                f"{live_server.url}/clients/documents/{IndividualClientFactory.create().uuid}/"
            )
            authenticated_browser.find_element_by_id("edit-button")

    @pytest.mark.webtest
    def test_get_authorized_change_shows_edit_button(
        self, live_server, authenticated_browser, logged_in_user
    ):
        content_type = ContentType.objects.get_for_model(Document)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_document", content_type=content_type),
            Permission.objects.get(
                codename="change_document", content_type=content_type
            ),
        )
        authenticated_browser.get(
            f"{live_server.url}/clients/documents/{IndividualClientFactory.create().uuid}/"
        )
        authenticated_browser.find_element_by_id("edit-button")

    def test_no_docs_uploaded_shows_notification(self, client, admin_user):
        client.force_login(admin_user)
        response = client.get(
            f"/clients/documents/{IndividualClientFactory.create().uuid}/", follow=False
        )

        assert response.status_code == 200
        assert response.templates[0].name == "clients/document_form.html"
        assert b"No documents uploaded yet" in response.content

    @pytest.mark.webtest
    def test_ui_view(self, live_server, admin_browser, client_individual_with_docs):

        admin_browser.get(
            f"{live_server.url}/clients/documents/{client_individual_with_docs.uuid}/"
        )

        # Shows edit button
        admin_browser.find_element_by_id("edit-button")

        # Shows the two documents
        admin_browser.find_element_by_id("id_form-0-status")
        status = admin_browser.find_element_by_id("id_form-1-status")

        # Shows the outstanding docs badges
        assert admin_browser.find_element_by_id("outstanding-badge").text == "1"
        assert admin_browser.find_element_by_id("unverified-badge").text == "1"

        # Shows the outstanding notification messages
        assert admin_browser.find_element_by_xpath(
            "//div[contains(text(), 'is outstanding')]"
        )
        assert admin_browser.find_element_by_xpath(
            "//div[contains(text(), 'has not been verified')]"
        )

        # Fields are disabled / read only
        assert status.get_attribute("disabled") == "true"

        # 'Documents' nav link is active
        assert "active" in admin_browser.find_element_by_xpath(
            "//a[text()='Documents']"
        ).get_attribute("class")


class TestWorkflowView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):

            request = rf.get(f"/clients/workflow/")
            request.user = logged_in_user
            WorkflowView.as_view()(request, uuid=IndividualClientFactory.create().uuid)

    def test_get_authorized_view(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(WorkflowComment)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_workflowcomment", content_type=content_type
            )
        )
        request = rf.get(f"/clients/workflow/", follow=False)
        request.user = logged_in_user
        response = WorkflowView.as_view()(
            request, uuid=IndividualClientFactory.create().uuid
        )

        assert response.status_code == 200

    def test_get_404(self, rf, admin_user):
        with pytest.raises(Http404):
            request = rf.get(f"/clients/workflow/")
            request.user = admin_user
            WorkflowView.as_view()(request, uuid=uuid.uuid4())

    @pytest.mark.webtest
    def test_get_authorized_view_ui(
        self, live_server, authenticated_browser, logged_in_user
    ):
        content_type = ContentType.objects.get_for_model(WorkflowComment)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_workflowcomment", content_type=content_type
            )
        )
        authenticated_browser.get(
            f"{live_server.url}/clients/workflow/{IndividualClientFactory.create().uuid}/"
        )

        # Does not show 'add comment' form
        try:
            authenticated_browser.find_element_by_id("add_comment-form")
            raise Exception(
                "'add_comment-form' should not be rendered for users with 'view' only permissions."
            )
        except NoSuchElementException:
            # Good
            assert True

        # OTB button is disabled
        assert "disabled" in authenticated_browser.find_element_by_id(
            "otp-button"
        ).get_attribute("class")


class TestFicaListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/clients/fica/")
            request.user = logged_in_user
            ClientDetailView.as_view()(request)

    @pytest.mark.webtest
    def test_ui_view(self, live_server, admin_browser):
        not_fica_approved = IndividualClientFactory.create()
        fica_approved = IndividualClientFactory.create()
        fica_approved.juristic_person.fica_compliant = True
        fica_approved.juristic_person.save()

        admin_browser.get(f"{live_server.url}/clients/fica/")

        # 'FIC Inbox' nav link is active
        assert "active" in admin_browser.find_element_by_id("fic_inbox").get_attribute(
            "class"
        )

        # Shows the non-compliant client only
        admin_browser.find_element_by_xpath(
            f"//a[text()='{not_fica_approved.get_full_name()}']"
        )
        try:
            admin_browser.find_element_by_xpath(
                f"//a[text()='{fica_approved.get_full_name()}']"
            )
        except NoSuchElementException:
            # Good
            assert True

        # Shows the non-compliant count badge
        assert admin_browser.find_element_by_id("not_fica_compliant-badge").text == "1"


class TestMarketOrderCreateView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(f"/clients/create/market_order/", follow=False)
            request.user = logged_in_user
            MarketOrderCreateView.as_view()(request)

    def test_get_authorized_add(self, client, logged_in_user):
        content_type = ContentType.objects.get_for_model(MarketOrder)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="add_marketorder", content_type=content_type
            )
        )
        response = client.get(
            f"/clients/market_order/create/{CompanyClientFactory.create().uuid}/",
            follow=False,
        )

        assert response.status_code == 200
        assert response.template_name[0] == "clients/market_order_form.html"

    def test_get_404(self, rf, admin_user):
        with pytest.raises(Http404):
            request = rf.get(f"/clients/market_order/create/")
            request.user = admin_user
            MarketOrderCreateView.as_view()(request, uuid=uuid.uuid4())

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui(self, live_server, admin_browser, request):
        security = SecurityFactory.create()
        position = PositionFactory.create(
            symbol=security.symbol, balance=100, available=90, locked=10,
        )

        request.addfinalizer(position.delete)
        request.addfinalizer(security.delete)

        admin_browser.get(
            f"{live_server.url}/clients/market_order/create/{position.account.client.uuid}/"
        )

        # Shows current holdings
        admin_browser.find_element_by_xpath(
            f"//td[contains(text(),'{security.symbol}')]"
        )

    @pytest.mark.webtest
    def test_ui_no_positions(self, live_server, admin_browser):
        client = CompanyClientFactory.create()

        admin_browser.get(
            f"{live_server.url}/clients/market_order/create/{client.uuid}/"
        )

        # Shows 'no securities found' message
        admin_browser.find_element_by_xpath(
            f"//div[contains(text(),'No securities found')]"
        )


class TestMarketOrderDetailView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            order = MarketOrderFactory.create()
            request = rf.get(f"/clients/market_order/{order.id}/")
            request.user = logged_in_user
            MarketOrderDetailView.as_view()(request, id=order.id)

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_approval_buttons(
        self, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            order = MarketOrderFactory.create()
            content_type = ContentType.objects.get_for_model(MarketOrder)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_marketorder", content_type=content_type
                )
            )
            authenticated_browser.get(
                f"{live_server.url}/clients/market_order/{order.id}/"
            )
            authenticated_browser.find_element_by_id(f"submit-approve-{ order.id }")
            authenticated_browser.find_element_by_id(f"submit-cancel-{order.id}")

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_shows_approve_and_cancel_buttons_for_new_orders(
        self,
        live_server,
        django_user_model,
        admin_browser,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):
        with mock.patch.object(
            django_user_model, "is_broker_representative", return_value=True
        ):
            new_order = MarketOrderFactory.create(
                account=client_individual_with_account_and_positions.account,
                status=MarketOrder.STATUS_CHOICES.booked,
                quantity=Decimal(10),
            )

            request.addfinalizer(new_order.delete)

            admin_browser.get(f"{live_server.url}/clients/market_order/{new_order.id}/")

            # 'Market Orders' nav link is active
            assert "active" in admin_browser.find_element_by_xpath(
                "//a[@id='market_orders']"
            ).get_attribute("class")

            # Shows approve and cancel button for new orders
            admin_browser.find_element_by_id(f"submit-approve-{new_order.id}")
            admin_browser.find_element_by_id(f"submit-cancel-{new_order.id}")

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_does_not_show_approve_and_cancel_buttons_if_not_authorized(
        self,
        live_server,
        authenticated_browser,
        logged_in_user,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):
        instruction_content_type = ContentType.objects.get_for_model(MarketOrder)
        client_content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_marketorder", content_type=instruction_content_type
            ),
            Permission.objects.get(
                codename="view_client", content_type=client_content_type
            ),
        )

        new_order = MarketOrderFactory.create(
            account=client_individual_with_account_and_positions.account,
            status=MarketOrder.STATUS_CHOICES.booked,
            quantity=Decimal(10),
        )
        request.addfinalizer(new_order.delete)

        authenticated_browser.get(
            f"{live_server.url}/clients/market_order/{new_order.id}/"
        )

        # 'Portfolio' nav link is active
        assert "active" in authenticated_browser.find_element_by_xpath(
            "//a[@id='market_orders']"
        ).get_attribute("class")

        # Does not show any approve or cancel buttons
        try:
            authenticated_browser.find_element_by_id(f"submit-approve-{new_order.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        try:
            authenticated_browser.find_element_by_id(f"submit-cancel-{new_order.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass


class TestMarketOrderClientListView:
    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get(
                f"/clients/market_order/", follow=False, kwargs={"uuid": uuid.uuid4()}
            )
            request.user = logged_in_user
            MarketOrderClientListView.as_view()(request)

    @pytest.mark.django_db
    def test_get_authorized_view(self, client, logged_in_user, request):
        account = AccountFactory.create()

        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        content_type = ContentType.objects.get_for_model(MarketOrder)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_marketorder", content_type=content_type
            )
        )
        response = client.get(
            f"/clients/market_orders/{account.client.uuid}/", follow=False
        )

        assert response.status_code == 200
        assert response.template_name[0] == "clients/market_order_client_list.html"

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_lists_orders(
        self,
        live_server,
        django_user_model,
        admin_browser,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):
        with mock.patch.object(
            django_user_model, "is_broker_representative", return_value=True
        ):
            new = MarketOrderFactory.create(
                account=client_individual_with_account_and_positions.account,
                status=MarketOrder.STATUS_CHOICES.booked,
                quantity=Decimal(10),
            )
            pending = MarketOrderFactory.create(  # Pending order
                account=client_individual_with_account_and_positions.account,
                status=MarketOrder.STATUS_CHOICES.pending,
                quantity=Decimal(20),
            )
            processing = MarketOrderFactory.create(  # Processing order
                account=client_individual_with_account_and_positions.account,
                status=MarketOrder.STATUS_CHOICES.submitted,
                quantity=Decimal(30),
            )
            request.addfinalizer(new.delete)
            request.addfinalizer(pending.delete)
            request.addfinalizer(processing.delete)

            admin_browser.get(f"{live_server.url}/clients/market_orders/")

            with wait_for_element_appears(
                admin_browser, "//table[@class='table text-nowrap']", timeout=5
            ):

                # 'Portfolio' nav link is active
                assert "active" in admin_browser.find_element_by_id(
                    "market_orders"
                ).get_attribute("class")

                # Shows the three market order instructions
                admin_browser.find_element_by_xpath(f"//td[contains(text(),'10')]")
                admin_browser.find_element_by_xpath(f"//td[contains(text(),'20')]")
                admin_browser.find_element_by_xpath(f"//td[contains(text(),'30')]")

                # Shows approve and cancel button for new order
                admin_browser.find_element_by_id(f"submit-approve-{new.id}")
                admin_browser.find_element_by_id(f"submit-cancel-{new.id}")

                # Shows 'new' and 'pending' counters with correct values
                assert admin_browser.find_element_by_id("new-badge").text == "1"
                assert admin_browser.find_element_by_id("pending-badge").text == "2"

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_lists_clicking_counters_shows_only_those_orders(
        self,
        live_server,
        admin_browser,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):
        new = MarketOrderFactory.create(  # New order
            account=client_individual_with_account_and_positions.account,
            status=MarketOrder.STATUS_CHOICES.booked,
            quantity=Decimal(10),
        )
        pending = MarketOrderFactory.create(  # Pending order
            account=client_individual_with_account_and_positions.account,
            status=MarketOrder.STATUS_CHOICES.pending,
            quantity=Decimal(20),
        )
        processing = MarketOrderFactory.create(  # Processing order
            account=client_individual_with_account_and_positions.account,
            status=MarketOrder.STATUS_CHOICES.submitted,
            quantity=Decimal(30),
        )

        request.addfinalizer(new.delete)
        request.addfinalizer(pending.delete)
        request.addfinalizer(processing.delete)

        admin_browser.get(f"{live_server.url}/clients/market_orders/")

        admin_browser.find_element_by_id("new-badge").click()  # New badge click

        with wait_for_element_appears(
            admin_browser, "//table[@class='table text-nowrap']", timeout=5
        ) as table:

            assert len(table.find_elements_by_xpath(".//tbody/tr")) == 1

            admin_browser.find_element_by_id(
                "pending-badge"
            ).click()  # Pending badge click

            wait_for_element_disappears(
                admin_browser, "//table[@class='table text-nowrap']", timeout=5
            )

            with wait_for_element_appears(
                admin_browser, "//table[@class='table text-nowrap']", timeout=5
            ) as refreshed_table:

                assert len(refreshed_table.find_elements_by_xpath(".//tbody/tr")) == 2

    def test_get_404(self, rf, admin_user):
        with pytest.raises(Http404):
            request = rf.get(f"/clients/market_orders/", follow=False)
            request.user = admin_user
            MarketOrderClientListView.as_view()(request, uuid=uuid.uuid4())

    @pytest.mark.django_db
    def test_get_context_data_adds_client_to_context(self, rf, request):
        account = AccountFactory.create()

        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        test_view = MarketOrderClientListView()
        test_view.object_list = []
        test_view.client = account.client
        api_request = rf.get(
            "/clients/market_orders/", kwargs={"uuid": account.client.uuid}
        )
        test_view.request = api_request

        assert test_view.get_context_data()["object"] == account.client

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_new_order_button_if_not_authorized(
        self, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            proto_client = IndividualClientFactory.create()
            content_type = ContentType.objects.get_for_model(MarketOrder)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_marketorder", content_type=content_type
                )
            )
            authenticated_browser.get(
                f"{live_server.url}/clients/market_orders/{proto_client.uuid}/"
            )
            authenticated_browser.find_element_by_id("new-button")

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_get_authorized_view_shows_new_order_button_if_authorized_and_registry_approved(
        self, live_server, authenticated_browser, logged_in_user, request
    ):
        with mock.patch(
            "django_currentuser.middleware.get_current_user", return_value=None
        ):
            client = IndividualClientFactory.create(
                registry_sync_active=True,
                registry_status=Client.REGISTRY_STATUS_CHOICES.approved,
                juristic_person_individual__fica_compliant=True,
            )

        request.addfinalizer(client.delete)
        request.addfinalizer(client.account.delete)

        content_type = ContentType.objects.get_for_model(MarketOrder)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_marketorder", content_type=content_type
            ),
            Permission.objects.get(
                codename="add_marketorder", content_type=content_type
            ),
        )
        authenticated_browser.get(
            f"{live_server.url}/clients/market_orders/{client.uuid}/"
        )
        authenticated_browser.find_element_by_id("new-button")

    @pytest.mark.webtest
    def test_get_authorized_view_does_not_show_new_order_button_if_not_registry_approved(
        self, live_server, authenticated_browser, logged_in_user
    ):
        with pytest.raises(NoSuchElementException):
            with mock.patch(
                "django_currentuser.middleware.get_current_user", return_value=None
            ):
                proto_client = IndividualClientFactory.create(
                    registry_sync_active=True,
                    registry_status=Client.REGISTRY_STATUS_CHOICES.pending,
                )

            content_type = ContentType.objects.get_for_model(MarketOrder)

            logged_in_user.user_permissions.add(
                Permission.objects.get(
                    codename="view_marketorder", content_type=content_type
                ),
                Permission.objects.get(
                    codename="add_marketorder", content_type=content_type
                ),
            )
            authenticated_browser.get(
                f"{live_server.url}/clients/market_orders/{proto_client.uuid}/"
            )
            authenticated_browser.find_element_by_id("new-button")

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_lists_orders_and_shows_approve_and_cancel_buttons_for_new_orders(
        self,
        live_server,
        django_user_model,
        admin_browser,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):
        with mock.patch.object(
            django_user_model, "is_broker_representative", return_value=True
        ):
            new = MarketOrderFactory.create(
                account=client_individual_with_account_and_positions.account,
                status=MarketOrder.STATUS_CHOICES.booked,
                quantity=Decimal(10),
            )
            pending = MarketOrderFactory.create(
                account=client_individual_with_account_and_positions.account,
                status=MarketOrder.STATUS_CHOICES.pending,
                quantity=Decimal(20),
            )
            processing = MarketOrderFactory.create(  # Processing order
                account=client_individual_with_account_and_positions.account,
                status=MarketOrder.STATUS_CHOICES.submitted,
                quantity=Decimal(30),
            )

            request.addfinalizer(new.delete)
            request.addfinalizer(pending.delete)
            request.addfinalizer(processing.delete)

            admin_browser.get(
                f"{live_server.url}/clients/market_orders/{client_individual_with_account_and_positions.uuid}/"
            )

            # 'Positions' nav link is active
            assert "active" in admin_browser.find_element_by_xpath(
                "//div[contains(@class,'content')]//a[text()='Positions']"
            ).get_attribute("class")

            # Shows the three orders
            admin_browser.find_element_by_xpath(f"//td[contains(text(),'10')]")
            admin_browser.find_element_by_xpath(f"//td[contains(text(),'20')]")
            admin_browser.find_element_by_xpath(f"//td[contains(text(),'30')]")

            # Shows approve and cancel button for new orders
            admin_browser.find_element_by_id(f"submit-approve-{new.id}")
            admin_browser.find_element_by_id(f"submit-cancel-{new.id}")

            try:
                # Does not show approve button for pending order
                admin_browser.find_element_by_id(f"submit-approve-{pending.id}")
                assert False  # Should not reach here
            except NoSuchElementException:
                pass

            # Shows cancel button for pending order.
            admin_browser.find_element_by_id(f"submit-cancel-{pending.id}")

    @pytest.mark.webtest
    @pytest.mark.django_db
    def test_ui_view_does_not_show_approve_and_cancel_buttons_if_not_authorized(
        self,
        live_server,
        authenticated_browser,
        logged_in_user,
        client_individual_with_account_and_positions,
        fee_fixtures,
        request,
    ):

        instruction_content_type = ContentType.objects.get_for_model(MarketOrder)
        client_content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_marketorder", content_type=instruction_content_type
            ),
            Permission.objects.get(
                codename="view_client", content_type=client_content_type
            ),
        )

        new = MarketOrderFactory.create(
            account=client_individual_with_account_and_positions.account,
            status=MarketOrder.STATUS_CHOICES.booked,
            quantity=Decimal(10),
        )
        pending = MarketOrderFactory.create(
            account=client_individual_with_account_and_positions.account,
            status=MarketOrder.STATUS_CHOICES.pending,
            quantity=Decimal(20),
        )

        request.addfinalizer(new.delete)
        request.addfinalizer(pending.delete)

        authenticated_browser.get(
            f"{live_server.url}/clients/market_orders/{client_individual_with_account_and_positions.uuid}/"
        )

        # 'Positions' nav link is active
        assert "active" in authenticated_browser.find_element_by_xpath(
            "//div[contains(@class,'content')]//a[text()='Positions']"
        ).get_attribute("class")

        # Shows the two deposit instructions
        authenticated_browser.find_element_by_xpath(f"//td[contains(text(),'10')]")
        authenticated_browser.find_element_by_xpath(f"//td[contains(text(),'20')]")

        # Does not show any approve or cancel buttons
        try:
            authenticated_browser.find_element_by_id(f"submit-approve-{new.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        try:
            authenticated_browser.find_element_by_id(f"submit-cancel-{new.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        try:
            authenticated_browser.find_element_by_id(f"submit-approve-{pending.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass

        try:
            authenticated_browser.find_element_by_id(f"submit-cancel-{pending.id}")
            assert False  # Should not reach here
        except NoSuchElementException:
            pass


class TestMarketOrderUpdateView:
    def test_get_unauthorized(self, rf, logged_in_user, fee_fixtures):
        order = MarketOrderFactory.create(status=MarketOrder.STATUS_CHOICES.new)
        with pytest.raises(PermissionDenied):
            request = rf.get(
                f"/clients/market_order/update/{order.id}/{MarketOrder.STATUS_CHOICES.pending}/",
                follow=False,
            )
            request.user = logged_in_user
            MarketOrderUpdateView.as_view()(request)

    @pytest.mark.skip(
        "To test views that contain dramatiq tasks: call task directly in the view instead of using the .send() method"
    )
    def test_post_authorized_update_updates_status(
        self, transactional_db, broker, worker, client, logged_in_user, fee_fixtures
    ):
        order = MarketOrderFactory.create(status=MarketOrder.STATUS_CHOICES.new)
        content_type = ContentType.objects.get_for_model(MarketOrder)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_marketorder", content_type=content_type
            ),
            Permission.objects.get(
                codename="change_marketorder", content_type=content_type
            ),
        )

        response = client.post(
            f"/clients/market_order/update/{order.id}/{MarketOrder.STATUS_CHOICES.pending}/",
            follow=True,
        )

        assert response.status_code == 200
        assert response.template_name[0] == "clients/market_order_client_list.html"

        order.refresh_from_db()
        assert order.status == MarketOrder.STATUS_CHOICES.processed

    def test_post_only_allows_status_changes_for_pending_and_cancelled(
        self, client, logged_in_user, fee_fixtures
    ):
        order = MarketOrderFactory.create(status=MarketOrder.STATUS_CHOICES.new)
        content_type = ContentType.objects.get_for_model(MarketOrder)

        logged_in_user.user_permissions.add(
            Permission.objects.get(
                codename="view_marketorder", content_type=content_type
            ),
            Permission.objects.get(
                codename="change_marketorder", content_type=content_type
            ),
        )
        response = client.post(
            f"/clients/market_order/update/{order.id}/{MarketOrder.STATUS_CHOICES.submitted}/",
            follow=True,
        )

        assert response.status_code == 400  # Bad request status code

    def test_post_404(self, rf, django_user_model, admin_user):
        with mock.patch.object(
            django_user_model, "broker_rep_id"
        ) as broker_rep_id_mock:
            broker_rep_id_mock.return_value = RepresentativeIDFactory.build()

            with pytest.raises(Http404):
                uuid_ = uuid.uuid4()
                request = rf.post(
                    f"/clients/market_order/update/{uuid_}/{MarketOrder.STATUS_CHOICES.pending}/",
                    follow=False,
                )
                request.user = admin_user
                MarketOrderUpdateView.as_view()(
                    request, id=uuid_, status=MarketOrder.STATUS_CHOICES.pending
                )

    def test_get_returns_405(self, rf, admin_user):
        uuid_ = uuid.uuid4()
        request = rf.get(
            f"/clients/market_order/update/{uuid_}/{MarketOrder.STATUS_CHOICES.pending}/",
            follow=False,
        )
        request.user = admin_user
        response = MarketOrderUpdateView.as_view()(
            request, id=uuid_, status=MarketOrder.STATUS_CHOICES.pending
        )

        assert response.status_code == 405
