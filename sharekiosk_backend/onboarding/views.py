from django.db.models import Q
from django_tables2 import columns, tables, SingleTableView

from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin

from extra_views import SearchableListMixin

from .models import Onboarding


class OnboardingTable(tables.Table):
    """Onboarding Table"""

    class Meta:
        model = Onboarding
        fields = (
            "email",
            "applicant_id",
            "status",
        )
        sequence = fields
        attrs = {"class": "table text-nowrap"}

    applicant_id = columns.Column(
        verbose_name="Applicant ID"
    )
    status = columns.Column(
        verbose_name="Status"
    )
    email = columns.Column(
        verbose_name="Email"
    )


class OnboardingListView(
    LoginRequiredMixin, PermissionRequiredMixin, SearchableListMixin, SingleTableView
):
    """Onboarding ListView"""
    permission_required = "clients.view_client"
    ordering = "-modified"

    model = Onboarding
    table_class = OnboardingTable

    search_fields = ["username", "email"]

    def get_queryset(self):
        qs = Onboarding.objects.all()
        query = self.get_search_query()
        if query:
            qs = qs.filter(
                Q(email=query) | Q(email__icontains=query) |
                Q(applicant_id__icontains=query) | Q(applicant_id=query) |
                Q(username__icontains=query) | Q(username=query)
            )
        return qs


onboarding_list_view = OnboardingListView.as_view()
