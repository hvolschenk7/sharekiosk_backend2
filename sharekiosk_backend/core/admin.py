import os
import pytz

from django.contrib.auth import get_user_model
from django.contrib import admin, messages
from django.conf import settings as django_settings
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils.html import format_html

from . import models
from .tasks import check_service_state, execute_script


@admin.register(models.ConnectionStatus)
class ConnectionStatusAdmin(admin.ModelAdmin):
    search_fields = ["host", "port", "alias"]
    list_filter = ["status"]
    list_display = ["__str__", "modified"]
    readonly_fields = ["host", "port", "status", "exception", "traceback"]


class ModifiedByFilter(admin.SimpleListFilter):
    title = 'Modified By'
    parameter_name = 'modified_by'

    def lookups(self, request, model_admin):
        return [(user.id, user.username) for user in get_user_model().objects.filter(is_superuser=True)]

    def queryset(self, request, queryset):
        if self.value():
            return queryset.filter(modified_by=self.value())
        return queryset


@admin.register(models.ServiceStatusLog)
class ServiceStatusLogAdmin(admin.ModelAdmin):
    actions = None
    search_fields = ["service__name", "message"]
    list_filter = ["service__name", "previous_status", ModifiedByFilter]
    list_display = ["service", "previous_status", "new_status", "modified_by", "modified"]
    readonly_fields = ["service", "previous_status", "new_status", "message", "exception"]

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(models.ServicesStatus)
class ServicesStatusAdmin(admin.ModelAdmin):
    search_fields = ["server_service_name", "name"]
    list_filter = ["status"]
    list_display = ["server_service_name", "name", "status", "status_info", "start", "stop",
                    "check_service_status", "modified"]

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        """
        Modify the urls to add the custom urls for the custom admin site.
        Returns
        -------
        Added custom urls to the project.
        """
        urls = super().get_urls()
        custom_urls = [
            path('<int:pk>/start/', self.admin_site.admin_view(self.start_process_view),
                 name='core_servicestatus_start'),
            path('<int:pk>/stop/', self.admin_site.admin_view(self.stop_process_view),
                 name='core_servicestatus_stop'),
            path('<int:pk>/check/', self.admin_site.admin_view(self.check_process_status_view),
                 name='core_servicestatus_check')
        ]
        return custom_urls + urls

    def status_info(self, obj):
        timezone = pytz.timezone('Africa/Johannesburg')
        return format_html(
            '<span class="tooltip">'
            '<span class="tooltiptext"> The status was last updated at {modified}. Click on '
            'check service status to see latest service status.'
            ' </span></span>', modified=obj.modified.astimezone(timezone).strftime('%Y-%m-%d %H:%M:%S')
        )

    status_info.short_description = "Status Info"
    status_info.allow_tags = True

    def start(self, obj):
        """
        Add the custom start button / link to the admin site.
        Parameters
        ----------
        obj

        Returns
        -------
        Added custom start button / link to the admin site.
        """
        return format_html('<a class="btn btn-success" href="{}">Start</a>',
                           reverse('admin:core_servicestatus_start', args=[obj.pk]))

    start.short_description = "Start"
    start.allow_tags = True

    def stop(self, obj):
        """
        Add the custom stop button / link to the admin site.
        Parameters
        ----------
        obj

        Returns
        -------
        Add the custom stop button / link to the admin site.
        """
        return format_html('<a class="btn btn-success" href="{}">Stop</a>',
                           reverse('admin:core_servicestatus_stop', args=[obj.pk]))

    stop.short_description = "Stop"
    stop.allow_tags = True

    def check_service_status(self, obj):
        """
        Add the custom check service status button / link to the admin site
        Parameters
        ----------
        obj

        Returns
        -------
        The custom check service status button / link to the admin site
        """
        return format_html('<a class="btn btn-success" href="{}">Check Service Status</a>',
                           reverse('admin:core_servicestatus_check', args=[obj.pk]))

    check_service_status.short_description = "Check Service Status"
    check_service_status.allow_tags = True

    def start_process_view(self, request, pk):
        """
        This is a custom view to start a service on django admin. It requires the service to be started.
        Parameters
        ----------
        request
        pk

        Returns
        -------
        It returns the user to the same view and invokes the process to start.
        """
        user = request.user or None
        obj = get_object_or_404(models.ServicesStatus, pk=pk)
        current_service_state = check_service_state(obj.server_service_name)

        if not current_service_state:
            messages.error(request, "Error in retrieving service status")
            return redirect(request.META.get('HTTP_REFERER', '..'))

        if current_service_state in [models.ServicesStatus.STATUS_CHOICES.running,
                                     models.ServicesStatus.STATUS_CHOICES.starting]:
            messages.error(request, "Service is already running / starting")
            return redirect(request.META.get('HTTP_REFERER', '..'))

        try:
            service_status_log = models.ServiceStatusLog.objects.create(
                service=obj, modified_by=user)
            service_status_log.save()
        except Exception as e:
            raise e

        bash_file_name = f'start_{obj.server_service_name}.sh'
        file_process_sh = os.path.join(django_settings.ROOT_DIR, 'utility', bash_file_name)

        self.message_user(request, f"{obj.name} service is now starting. "
                                   f"Please wait for service to start and confirm service is ready after a minimum "
                                   f"of 5 minutes.")

        execute_script.send_with_options(
            args=(obj.id,), kwargs={'service_request_type': 'start',
                                    'file_process_sh': file_process_sh,
                                    'service_status_log': service_status_log.id})

        return redirect(request.META.get('HTTP_REFERER', '..'))

    def stop_process_view(self, request, pk):
        """
        This is a custom view to stop the service on Django Admin.
        Parameters
        ----------
        request
        pk

        Returns
        -------
        The view returns the user to the same page while invoking the stop process via a subprocess.
        """
        user = request.user or None
        obj = get_object_or_404(models.ServicesStatus, pk=pk)
        try:
            service_status_log = models.ServiceStatusLog.objects.create(
                service=obj, modified_by=user)
            service_status_log.save()
        except Exception as e:
            raise e

        bash_file_name = f'stop_{obj.server_service_name}.sh'
        file_process_sh = os.path.join(django_settings.ROOT_DIR, 'utility', bash_file_name)

        execute_script.send_with_options(
            args=(obj.id,), kwargs={'service_request_type': 'stop',
                                    'file_process_sh': file_process_sh,
                                    'service_status_log': service_status_log.id})

        self.message_user(request, f"{obj.name} service is now stopping. "
                                   f"Please wait for service to stop and confirm service has stopped.")

        return redirect(request.META.get('HTTP_REFERER', '..'))

    def format_message_status(self, request, obj, status):
        """
        This is a custom function to format the status message either to green, grey or red depending on the
        status of the service.
        Parameters
        ----------
        obj
        request
        status

        Returns
        -------
        None
        """

        if status == 'RUNNING':
            self.message_user(request, f"{obj.name} service status is:{status}")
        elif status == 'STARTING':
            self.message_user(request, f"{obj.name} service status is:{status}", level=messages.INFO)
        else:
            self.message_user(request, f"{obj.name} service status is:{status}", level=messages.ERROR)

    def check_process_status_view(self, request, pk):
        """
        This is a custom view to check the status of an existing service.
        Parameters
        ----------
        request
        pk

        Returns
        -------
        The status of the existing service.
        """
        obj = get_object_or_404(models.ServicesStatus, pk=pk)
        current_service_state = check_service_state(obj.server_service_name)
        if current_service_state:
            self.format_message_status(request, obj, current_service_state)
        else:
            messages.error(request, f"Error in retrieving {obj.name} service status.")
        return redirect(request.META.get('HTTP_REFERER', '..'))
