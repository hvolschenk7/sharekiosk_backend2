from collections.__init__ import OrderedDict

from django import forms
from crispy_forms.helper import FormHelper
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.forms.utils import ErrorList

from .utils import rgetattr


class Span(forms.Widget):
    template_name = "/forms/widgets/span.html"


class NestedModelForm(forms.ModelForm):
    """
    Allows editing nested model structures in a single form.
    """

    def __init__(
        self,
        data=None,
        files=None,
        auto_id="id_%s",
        prefix=None,
        initial=None,
        error_class=ErrorList,
        label_suffix=None,
        empty_permitted=False,
        instance=None,
        parent_instance=None,
        use_required_attribute=None,
        read_only=False,
    ):

        parent_model = getattr(self.Meta, "parent_model", None)
        if parent_model is None and getattr(self.Meta, "nested_forms", None) is None:
            raise ImproperlyConfigured(
                "Creating a NestedModelForm without either the 'parent_form' or 'nested_forms'"
                " attributes is prohibited;"
            )

        if (
            parent_model is not None
            and getattr(self.Meta, "foreign_key_field", None) is None
        ):
            raise ImproperlyConfigured(
                "Creating a NestedModelForm with a 'parent_model' without providing a 'foreign_key_field'"
                " attributes is prohibited;"
            )

        # Automatically set the prefix
        if prefix is None:
            prefix = getattr(
                self.Meta, "foreign_key_field", self.Meta.model.__name__.lower()
            )

        super().__init__(
            data=data,
            files=files,
            auto_id=auto_id,
            prefix=prefix,
            initial=initial,
            error_class=error_class,
            label_suffix=label_suffix,
            empty_permitted=empty_permitted,
            instance=instance,
            use_required_attribute=use_required_attribute,
        )

        self.parent_instance = parent_instance
        self.helper = FormHelper()
        self.helper.html5_required = (
            True
        )  # Ensures that the 'required' HTML attribute is set - used by select2.js
        self.configure_form(read_only=read_only)

    def configure_form(self, read_only=False):
        # Don't display <form> tag for each individual form
        self.helper.form_tag = False
        if read_only:
            for field in self.fields.values():
                field.widget = Span()

        return self

    def get_nested_forms(self, **form_kwargs):
        # Get nested forms
        forms = OrderedDict({self.prefix: self})

        parent_instance = form_kwargs.get("instance", None)
        for nested_form_class in self.Meta.nested_forms:
            nested_instance = parent_instance

            if parent_instance is not None:
                nested_instance = rgetattr(
                    parent_instance, nested_form_class.Meta.foreign_key_field
                )

                try:
                    if nested_instance is not None:
                        # Check to ensure that the nested instance is itself a model instance
                        getattr(nested_instance, "pk")
                    elif form_kwargs.get("read_only", False):
                        # Don't need to show empty forms in display mode
                        continue
                except AttributeError:
                    # No attributes: must be a queryset - get object
                    # TODO: validate assumption that there will always be a 1:1 relationship
                    # between "instance" and "nested_instance"?
                    nested_instance = nested_instance.get()

            form_kwargs["parent_instance"] = parent_instance
            form_kwargs["instance"] = nested_instance
            nested_form = nested_form_class(**form_kwargs)

            forms[nested_form.Meta.foreign_key_field] = nested_form
            if getattr(nested_form.Meta, "nested_forms", None):
                forms = OrderedDict(
                    {**forms, **nested_form.get_nested_forms(**form_kwargs)}
                )

        return forms

    @classmethod
    def save_forms(cls, forms):
        with transaction.atomic():

            foreign_instances = {}
            last_object = None

            def update_foreignkey_fields(form):
                for (
                    foreign_class,
                    foreign_key_relationships,
                ) in foreign_instances.items():
                    if isinstance(form.instance, foreign_class):

                        for attr, instance in foreign_key_relationships.items():
                            setattr(form.instance, attr, instance)

            def store_foreign_instances(form):
                if hasattr(form.Meta, "parent_model"):
                    foreign_key_relationships = foreign_instances.get(
                        form.Meta.parent_model, {}
                    )
                    foreign_key_relationships[form.Meta.foreign_key_field] = last_object

                    foreign_instances[
                        form.Meta.parent_model
                    ] = foreign_key_relationships

            # Create instances in reverse order, resolving foreign fields as necessary
            for form in reversed(forms.values()):
                update_foreignkey_fields(form)
                last_object = form.save()

                store_foreign_instances(form)

            return last_object
