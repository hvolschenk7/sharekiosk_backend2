
from .clients.models import Client

def filtered_clients(user):
    return Client.objects.filter(clientaccessgroup__access_group__in=user.accessgroup_set.all()).distinct()

def get_filtered_data(user, model_primary, model_secondary=None, order_by_fields=None, filter_field_secondary="client"):
     if user.accessgroup_set.exists():
         clients = filtered_clients(user)
         if model_secondary:
             filter_field = str(model_primary.__name__).lower()
             if order_by_fields:
                 data = model_secondary.objects.filter(**{f"{filter_field}__client__in": clients}).order_by(*order_by_fields)
             else:
                 data = model_secondary.objects.filter(**{f"{filter_field}__client__in": clients}).order_by("-modified", "-created")
         else:
             if order_by_fields:
                 data = model_primary.objects.filter(**{f"{filter_field_secondary}__in": clients}).order_by(*order_by_fields)
             else:
                 data = model_primary.objects.filter(**{f"{filter_field_secondary}__in": clients}).order_by("-modified", "-created")
     else:
         if model_secondary:
             if order_by_fields:
                 data = model_secondary.objects.all().order_by(*order_by_fields)
             else:
                 data = model_secondary.objects.all().order_by("-modified", "-created")
         else:
             if order_by_fields:
                 data = model_primary.objects.all().order_by(*order_by_fields)
             else:
                 data = model_primary.objects.all().order_by("-modified", "-created")
     # if order_by_fields:
     #     data = data.order_by(*order_by_fields)
     # else:
     #     data = data.order_by("-modified", "-created")
     return data

