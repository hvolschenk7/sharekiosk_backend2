import functools
import logging
import socket
from collections.abc import MutableMapping, Mapping
from contextlib import closing
from datetime import timedelta, time, datetime
from decimal import Decimal, ROUND_DOWN
from socket import AF_INET, SOCK_STREAM

from django.conf import settings
from django.template.loader import get_template, select_template
from django.utils import timezone
from django_tables2 import tables
from model_utils.models import TimeStampedModel
from tenacity import retry, wait_exponential, stop_after_attempt

from sharekiosk_backend.market.models import PublicHoliday


logger = logging.getLogger(__name__)


EPOCH = datetime(1970, 1, 1, tzinfo=settings.DEFAULT_UTC_TIMEZONE)


def rgetattr(obj, attr, *args):
    """
    Recursively looks for all attributes 'attr' in 'obj'.

    :param obj: The root object to find the attribute for.
    :param attr: The attribute to look for
    """

    def _getattr(obj, attr):
        return getattr(obj, attr, *args)

    return functools.reduce(_getattr, [obj] + attr.split("."))


def log_before_sleep(retry_state):
    if retry_state.attempt_number < 1:
        log_level = logging.INFO
    else:
        log_level = logging.WARNING
    logger.log(
        log_level,
        f"Retrying {retry_state.fn}: attempt %{retry_state.attempt_number} ended "
        f"with: {retry_state.outcome}.",
    )


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=5),
    stop=stop_after_attempt(5),
    before_sleep=log_before_sleep,
    reraise=True,
)
def tenacious_get(api_client, url, format_="json", force_codec=False):
    return api_client.get(url, format=format_, force_codec=force_codec)


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=5),
    stop=stop_after_attempt(5),
    before_sleep=log_before_sleep,
    reraise=True,
)
def tenacious_action(
    api_client,
    document,
    keys,
    params=None,
    validate=True,
    overrides=None,
    action=None,
    encoding=None,
    transform=None,
):
    return api_client.action(
        document,
        keys,
        params=params,
        validate=validate,
        overrides=overrides,
        action=action,
        encoding=encoding,
        transform=transform,
    )


@retry(
    wait=wait_exponential(multiplier=1, min=2, max=5),
    stop=stop_after_attempt(3),
    before_sleep=log_before_sleep,
    reraise=True,
)
def _tenacious_check_connection(host, port):
    client_socket = socket.socket(AF_INET, SOCK_STREAM)
    client_socket.settimeout(2)
    with closing(client_socket) as closing_socket:
        closing_socket.connect((host, port))


def can_connect(host, port):
    try:
        _tenacious_check_connection(host, port)
        return True, None
    except (ConnectionRefusedError, socket.timeout) as e:
        return False, e


def get_django_tables2_html(context, request, template_name=None):
    """
    Based on django_tables2.templatetags.RenderTableNode. Given a fully populated context, returns the rendered HTML
    for the django_tables.

    Useful for AJAX calls that only need to update the table's content.

    :param context: Django context. Must contain a fully initialized 'table' object (either the queryset of results to
                    display in the table or a tables.Table object).
    :param request: The request object for rendering the table.
    :param template_name: Optional - can be used to override the tables2 html template that should be used to render
                          the table.
    :return: The django_tables2 HTML fragment - should be equivalent to the output returned by the 'render_table'
             template tag.
    """
    table = context.get("table")

    if isinstance(table, tables.Table):
        pass
    elif hasattr(table, "model"):
        queryset = table

        table = tables.table_factory(model=queryset.model)(queryset, request=request)
    else:
        klass = type(table).__name__
        raise ValueError(f"Expected table or queryset, not {klass}")

    if template_name is None:
        template_name = table.template_name

    if isinstance(template_name, str):
        template = get_template(template_name)
    else:
        # assume some iterable was given
        template = select_template(template_name)

    try:
        # HACK:
        # TemplateColumn benefits from being able to use the context
        # that the table is rendered in. The current way this is
        # achieved is to temporarily attach the context to the table,
        # which TemplateColumn then looks for and uses.
        table.context = context
        table.before_render(request)

        return template.render(context={"table": table}, request=request)
    finally:
        del table.context


def render_value(value, decimals=2):
    """
    Add thousands separator and set precision for decimal values to be rendered on screen.

    :param value: The value being rendered in the current column.
    :param decimals: the number of decimal places to display
    :return: The value with thousands separator added, and two decimals for cash values.
    """
    format_string = "{:0,." + str(decimals) + "f}"
    return format_string.format(value)


def is_market_open(retries_so_far, exception):
    """
    Checks if the market is open, based on scheduled market hours.

    :return: True if the market is scheduled to be open right now.
    """
    return delay_to_market_hours() == 0


def is_registry_available(retries_so_far, exception):
    """
    Checks if the registry system is available and ready to accept PUT / PATCH requests.

    :return: True if the registry is scheduled to be available right now.
    """
    return delay_to_registry_available() == 0


def find_earliest_trading_date(date_, closing_time):
    """
    Find the earliest available trading opportunity (i.e. when market is expected to be open, accounting for
    weekends and public holidays)
    """

    # public_holidays = (
    #     PublicHoliday.objects.filter(date__gte=date_)
    #     .values_list("date", flat=True)
    #     .order_by("date")[:10]
    # )

    public_holidays = PublicHoliday.objects.filter(date__gte=date_).order_by("date")[:10]

    holidays_map = {holiday.date: holiday for holiday in public_holidays}

    if date_.time() >= closing_time:
        # Market already closed, move to next day
        date_ += timedelta(days=1)

    # Iterate through days until we find a day that is neither a full public holiday or weekend
    while True:
        holiday = holidays_map.get(date_.date())

        if date_.isoweekday() in (6, 7):
            date_ += timedelta(days=1)
            continue

        if holiday and not holiday.is_market_open:
            date_ += timedelta(days=1)
            continue

        break

    return date_


def check_public_holiday_market_info(market_open_offset=0):
    current_datetime = timezone.localtime()

    open_hour, open_minute = settings.MARKET_OPEN.split(":")
    open_hour = int(open_hour)
    open_minute = int(open_minute)

    market_open = current_datetime.replace(hour=open_hour, minute=open_minute) + timedelta(
        milliseconds=market_open_offset
    )

    public_holiday = (
        PublicHoliday.objects.filter(date=current_datetime.date()).first()
    )

    if public_holiday and public_holiday.is_market_open:
        market_close = current_datetime.replace(
            hour=public_holiday.close_time.hour,
            minute=public_holiday.close_time.minute,
        )
        if market_open <= current_datetime <= market_close:
            return True, "open", market_close
        elif market_open > current_datetime:
            return True, "before_market", market_close
        else:
            return True, "closed", market_close

    return False, None, None


# TODO: we should ideally be able to interrogate the market directly, instead of relying on a schedule.
def delay_to_market_hours(market_open_offset=0, market_close_offset=0):
    """
    Utility method for scheduling Dramatiq tasks to coincide with periods that the market is expected to be open and
    ready to accept new order instructions.

    The offsets can be used to move market hours earlier (a negative offset) or later (a positive offset). This is
    useful if a long running task should only be started if there is enough time to complete it before the market
    closes, for example.

    :param market_open_offset: Time in milliseconds to offset market opening hours.
    :param market_close_offset: Time in milliseconds to offset market closing hours.
    :return: Time in milliseconds until the market will be open again. Returns 0 if market is currently open.
    """
    open_hour, open_minute = settings.MARKET_OPEN.split(":")
    close_hour, close_minute = settings.MARKET_CLOSE.split(":")

    open_hour = int(open_hour)
    open_minute = int(open_minute)
    close_hour = int(close_hour)
    close_minute = int(close_minute)

    current_datetime = timezone.localtime()

    closing_time = datetime.combine(
        current_datetime.date(), time(close_hour, close_minute)
    ) + timedelta(milliseconds=market_close_offset)

    closing_time = closing_time.time()

    market_open = find_earliest_trading_date(current_datetime, closing_time)

    is_holiday, holiday_market_status, close_time = check_public_holiday_market_info(market_open_offset)

    # On half day public holidays, ensure orders are submitted to the market and propagate proper order submission
    if is_holiday:
        if holiday_market_status == "before_market":
            market_open_time = current_datetime.replace(hour=open_hour, minute=open_minute)
            return (market_open_time.timestamp() - current_datetime.timestamp()) * 1_000
        elif holiday_market_status == "open":
            return 0
        elif holiday_market_status == "closed":
            market_open = find_earliest_trading_date(current_datetime, close_time.time())


    # Factor in offsets.
    market_open = market_open.replace(hour=open_hour, minute=open_minute) + timedelta(
        milliseconds=market_open_offset
    )

    market_close = market_open.replace(
        hour=close_hour, minute=close_minute
    ) + timedelta(milliseconds=market_close_offset)

    if market_open <= current_datetime <= market_close:
        # Intra day, don't wait
        return 0

    # Too early, wait until market opens
    return (market_open.timestamp() - current_datetime.timestamp()) * 1_000


def delay_to_registry_available():
    """
    Utility method for scheduling Dramatiq tasks to coincide with periods that the registry is expected to be online
    and ready to accept API requests.

    The schedule is currently from 7am to 5pm on weekdays.

    :return: Time in milliseconds until the registry will be available again. Returns 0 if registry is currently
    available.
    """

    # Market hours are currently from 9am to 4pm. So we need to offset this for the registry to be available
    # two hours earlier and one hour later. We offset the market hours by 5 minutes on each side in order to provide a
    # margin of safety, so that the system does not try to interact with the registry before 7:05 or after 16:55.
    return delay_to_market_hours(
        market_open_offset=-6_900_000, market_close_offset=3_300_001
    )


def get_foreign_fields(instance):
    """
    Get all explicitly defined foreign fields for instance.

    :param instance: The model instance to find foreign fields for.
    :return: A list of foreign relationship field names.
    """
    foreign_fields = []

    for field in instance._meta.get_fields():
        if (
            field.related_model is not None  # Must be a related model field
            # Only interested in models in our own application modules.
            and field.related_model.__module__.startswith("sharekiosk_backend")
            # Must be explicitly defined, skip Django's auto created fields
            and (not field.auto_created or field.concrete)
        ):
            foreign_fields.append(field.name)

    return foreign_fields


def get_latest_modified_time(instance):
    """
    Gets the latest 'modified' time for the given model instance and all
    related instances.

    :param instance: The model instance to find modified times for.
    :return: The latest modified time that could be found in the instance
    hierarchy.
    """

    latest_modified = None
    checked_instances = set()

    def _check_modified_related(instance, latest_modified):
        if instance in checked_instances:
            # Already checked, skip
            return latest_modified

        if isinstance(instance, TimeStampedModel):
            if latest_modified is None or instance.modified > latest_modified:
                # Instance was modified more recently - use this timestamp for future reference.
                latest_modified = instance.modified

        checked_instances.add(instance.pk)

        # Also check if any related models have a later modified time.
        foreign_fields = get_foreign_fields(instance)

        if len(foreign_fields) > 1:
            # Optimization: pre-fetch fields
            instance = (
                type(instance)
                .objects.select_related(*foreign_fields)
                .get(pk=instance.pk)
            )

        for field_name in foreign_fields:
            related_objects = getattr(instance, field_name)
            try:
                # Optimistic fetch of many-to-many relationships.
                related_objects = related_objects.all()
            except AttributeError:
                # Not many-to-many, use as-is.
                related_objects = [related_objects]

            # Only need to check the object if it is not None and have not been checked before
            objects_to_check = [
                related_object
                for related_object in related_objects
                if related_object is not None
                and related_object.pk not in checked_instances
            ]
            for check_object in objects_to_check:
                latest_modified = _check_modified_related(check_object, latest_modified)

        return latest_modified

    return _check_modified_related(instance, latest_modified)


def value_or_empty(value):
    return value if value is not None else ""


def rec_merge(d1, d2):
    """
    Update two dicts of dicts recursively, if either mapping has leaves that are non-dicts,
    the second's leaf overwrites the first's.

    Based on: https://stackoverflow.com/questions/7204805/dictionaries-of-dictionaries-merge/24088493#24088493
    """
    for k, v in d1.items():
        if k in d2:
            if all(isinstance(e, MutableMapping) for e in (v, d2[k])):
                d2[k] = rec_merge(v, d2[k])
            # We could further check types and merge as appropriate here.
    d3 = d1.copy()
    d3.update(d2)
    return d3


def get_duplicate_keys(var):
    """
    Finds all duplicate keys in a nested dictionary structure.

    :param var: a (nested) Mapping
    :return: A set of keys that occur more than once in Mapping.
    """
    keys_seen = set()
    duplicates = set()

    def find_duplicates(var):
        if hasattr(var, "items"):
            for k, v in var.items():
                if k in keys_seen:
                    duplicates.add(k)

                keys_seen.add(k)

                if isinstance(v, Mapping):
                    find_duplicates(v)
                elif isinstance(v, list):
                    for d in v:
                        find_duplicates(d)

    find_duplicates(var)

    return duplicates


def round_decimal(value, decimals=2, rounding=ROUND_DOWN):
    decimal_places = Decimal(10) ** (decimals * -1)
    return value.quantize(decimal_places, rounding=rounding)
