from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.db.models import Q
from django.utils.encoding import force_text


class ClientQueryset(models.QuerySet):
    def fica_compliant(self):
        return self.filter(
            Q(juristic_person_individual__fica_compliant=True)
            | Q(juristic_person_company__fica_compliant=True)
            | Q(juristic_person_trust__fica_compliant=True)
        )

    def not_fica_compliant(self):
        return self.filter(
            Q(juristic_person_individual__fica_compliant=False)
            | Q(juristic_person_company__fica_compliant=False)
            | Q(juristic_person_trust__fica_compliant=False)
        )


class CashInstructionQueryset(models.QuerySet):
    def new(self):
        from atrade_backend.clients.models import CashInstruction
        return self.filter(status=CashInstruction.STATUS_CHOICES.new)

    def in_processing(self):
        from atrade_backend.clients.models import CashInstruction
        return self.filter(
            Q(status=CashInstruction.STATUS_CHOICES.pending)
            | Q(status=CashInstruction.STATUS_CHOICES.processed)
        )


class DocumentTypeQueryset(models.QuerySet):
    def _apply_filter_string(self, doc_types, juristic_person):

        filtered_doc_types = []

        for doc_type in doc_types:
            if doc_type.filter_string is not None and len(doc_type.filter_string) > 0:
                filters = doc_type.filter_string.split(",")
                for filter_ in filters:
                    values = filter_.split("=")
                    if len(values) == 1:
                        # Existence and not None check
                        if (
                            getattr(juristic_person, values[0].strip(), None)
                            is not None
                        ):
                            filtered_doc_types.append(doc_type)
                            break
                    elif len(values) == 2:
                        key, value = values[0].strip(), values[1].strip().lower()
                        instance_value = getattr(juristic_person, key, None)
                        if (
                            instance_value is not None
                            and force_text(instance_value).strip().lower() == value
                        ):
                            filtered_doc_types.append(doc_type)
                            break
                    else:
                        raise ValueError(f"Could not parse filter string '{filter_}'")
            else:
                filtered_doc_types.append(doc_type)

        return filtered_doc_types

    def get_document_types(self, juristic_person):
        content_type = ContentType.objects.get_for_model(type(juristic_person))

        all_doc_types = self.filter(
            Q(juristic_person_type=content_type) | Q(juristic_person_type__exact=None)
        )

        return self._apply_filter_string(all_doc_types, juristic_person)
