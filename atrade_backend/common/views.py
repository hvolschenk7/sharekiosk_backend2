from django.contrib import messages
from django.http import HttpResponseRedirect
from django.views.generic import CreateView, UpdateView, DetailView
from django.views.generic.edit import ModelFormMixin

from atrade_backend.common.forms import NestedModelForm


class NestedFormView(ModelFormMixin):
    """ View containing one or more nested forms. """

    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} saved!"

    @property
    def error_message(self):
        return f"Error saving {self.model._meta.verbose_name.capitalize()} - please review validation errors for details."

    def get_forms(self, read_only=False):
        """
           Starting at the parent form instance, try to instantiate each nested form recursively.
        """
        form_kwargs = self.get_form_kwargs()
        form_kwargs["read_only"] = read_only

        # Get parent form
        form = self.form_class(**form_kwargs)
        return form.get_nested_forms(**form_kwargs)

    def get_context_data(self, **kwargs):
        """Add all forms to the context """

        # We need to replicate a lot of the logic of the parent
        # classes here to avoid the call to FormMixin.get_context_data.
        # This prevents the unnecessary call to 'get_form' which would
        # add 'form' to the context.
        if self.object:
            kwargs["object"] = self.object
            context_object_name = self.get_context_object_name(self.object)
            if context_object_name:
                kwargs[context_object_name] = self.object

        if "view" not in kwargs:
            kwargs["view"] = self
        if self.extra_context is not None:
            kwargs.update(self.extra_context)

        if "forms" not in kwargs:
            kwargs["forms"] = self.get_forms()

        return kwargs

    def post(self, request, *args, **kwargs):

        forms = self.get_forms()

        # Run through all of the form validations so that the
        # error dictionaries are populated
        forms_valid = all(form.is_valid() for form in forms.values())
        if not forms_valid:
            messages.error(request, self.error_message)
            return self.forms_invalid(forms)

        messages.success(request, self.success_message)
        return self.forms_valid(forms)

    def form_invalid(self, form):
        raise NotImplemented("Please use 'forms_invalid' instead for MultiFormViews")

    def forms_invalid(self, forms):
        """If the forms are invalid, render the invalid forms."""
        return self.render_to_response(self.get_context_data(forms=forms))

    def form_valid(self, form):
        raise NotImplemented("Please use 'forms_valid' instead for MultiFormViews")

    def forms_valid(self, forms):
        """If the forms are valid, save the associated models."""
        self.object = NestedModelForm.save_forms(forms)

        return HttpResponseRedirect(self.get_success_url())


class BaseNestedFormCreateView(NestedFormView, CreateView):
    @property
    def success_message(self):
        return f"{self.model._meta.verbose_name.capitalize()} created!"

    @property
    def error_message(self):
        return f"Error creating new {self.model._meta.verbose_name.capitalize()} - please review validation errors for details."

    def post(self, request, *args, **kwargs):

        self.object = None
        return super(BaseNestedFormCreateView, self).post(request, *args, **kwargs)


class BaseNestedFormUpdateView(NestedFormView, UpdateView):
    def post(self, request, *args, **kwargs):

        self.object = self.get_object()
        return super(BaseNestedFormUpdateView, self).post(request, *args, **kwargs)


class BaseNestedFormDetailView(NestedFormView, DetailView):
    def get_forms(self, read_only=True):
        # Get forms in read-only mode.
        return super(BaseNestedFormDetailView, self).get_forms(read_only=True)
