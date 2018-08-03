from collections import OrderedDict

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseRedirect
from django.views.generic import CreateView, DetailView, UpdateView, ListView
from django.views.generic.edit import ModelFormMixin

from .models import Client
from . import forms


class MultiFormView:
    """ View containing one ore more nested forms. """

    # A dictionary of tuples used to find related objects relative to the root instance and
    # create a nested form for each.
    #
    # Format:
    #   form_prefix: (form_class, attribute string)
    form_classes = OrderedDict({})

    def get_forms(self, read_only=False):
        form_kwargs = self.get_form_kwargs()
        return forms.get_forms(self.form_classes, read_only=read_only, **form_kwargs)

    def get_context_data(self, **kwargs):
        """ Add all forms to the context """
        if "view" not in kwargs:
            kwargs["view"] = self
        if self.extra_context is not None:
            kwargs.update(self.extra_context)

        if "forms" not in kwargs:
            kwargs["forms"] = self.get_forms()

        return kwargs

    def forms_invalid(self, forms):
        """If the forms are invalid, render the invalid forms."""
        return self.render_to_response(self.get_context_data(forms=forms))

    def forms_valid(self, forms, root_instance=None):
        """If the form is valid, save the associated model."""
        for form in forms.values():
            form.save()

        return HttpResponseRedirect(self.get_success_url())


class BaseMultiFormCreateView(MultiFormView, CreateView):
    def post(self, request, *args, **kwargs):

        self.object = None
        forms = self.get_forms()

        has_errors = False
        for form in forms.values():
            # Run through all of the form validations
            has_errors = not form.is_valid() or has_errors

        if has_errors:
            messages.error(
                request,
                f"{form.instance._meta.verbose_name.capitalize()} creation failed - please review validation errors below for details.",
            )
            return self.forms_invalid(forms)

        messages.success(
            request, f"{form.instance._meta.verbose_name.capitalize()} created!"
        )
        return self.forms_valid(forms, root_instance=form.instance)

    def forms_valid(self, forms, root_instance=None):
        # No easy way to determine order in which objects should be created and how
        # to set foreign key relationships.
        raise NotImplemented(
            "No 'forms_valid' method implemented for creating new model objects"
        )


class BaseMultiFormUpdateView(MultiFormView, UpdateView):
    def post(self, request, *args, **kwargs):

        self.object = self.get_object()
        forms = self.get_forms()

        has_errors = False
        for form in forms.values():
            # Run through all of the form validations
            has_errors = form.is_valid() or has_errors

        if has_errors:
            messages.error(
                request,
                f"Could not save {form.instance._meta.verbose_name} record - please review validation errors below for details.",
            )
            return self.forms_invalid(forms)

        messages.success(
            request, f"{form.instance._meta.verbose_name.capitalize()} updated!"
        )

        return self.forms_valid(forms)


class BaseMultiFormDetailView(MultiFormView, DetailView):
    def get_forms(self, read_only=True):
        # Get forms in read-only mode.
        return super(BaseMultiFormDetailView, self).get_forms(read_only=True)


class ClientViewMixin:
    form_classes = OrderedDict(
        {
            "next_of_kin": (
                forms.NextOfKinForm,
                "juristic_person_individual.contact.next_of_kin",
            ),
            "contact": (forms.ContactForm, "juristic_person_individual.contact"),
            "bank_account": (
                forms.BankAccountForm,
                "juristic_person_individual.bank_account",
            ),
            "address": (forms.AddressForm, "juristic_person_individual.address"),
            "individual": (forms.IndividualForm, "juristic_person_individual"),
            "user": (forms.UserForm, "user"),
            "client": (forms.ClientForm, ""),
        }
    )


class ClientListView(LoginRequiredMixin, ListView):

    model = Client
    paginate_by = 50


client_list_view = ClientListView.as_view()


class ClientCreateView(LoginRequiredMixin, ClientViewMixin, BaseMultiFormCreateView):

    model = Client
    form_class = forms.ClientForm

    def forms_valid(self, forms, root_instance=None):
        """If the form is valid, save the associated models."""
        bank_account = forms["bank_account"].save()
        address = forms["address"].save()

        contact = forms["contact"].save()
        next_of_kin_form = forms["next_of_kin"]
        next_of_kin_form.instance.for_contact = contact
        next_of_kin_form.save()

        individual_form = forms["individual"]

        individual_form.instance.bank_account = bank_account
        individual_form.instance.address = address
        individual_form.instance.contact = contact
        individual = individual_form.save()

        user = forms["user"].save()

        client_form = forms["client"]
        client_form.instance.user = user
        client_form.instance.juristic_person_individual = individual

        self.object = client_form.save()

        return HttpResponseRedirect(self.get_success_url())


client_create_view = ClientCreateView.as_view()


class ClientUpdateView(LoginRequiredMixin, ClientViewMixin, BaseMultiFormUpdateView):

    model = Client
    form_class = forms.ClientForm

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_update_view = ClientUpdateView.as_view()


class ClientDetailView(LoginRequiredMixin, ClientViewMixin, BaseMultiFormDetailView):

    model = Client
    form_class = forms.ClientForm

    slug_field = "uuid"
    slug_url_kwarg = "uuid"


client_detail_view = ClientDetailView.as_view()
