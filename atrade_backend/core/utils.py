import functools
import logging
import socket
from contextlib import closing
from datetime import datetime, timedelta
from socket import AF_INET, SOCK_STREAM

from django.conf import settings
from django.template.loader import get_template, select_template
from django.utils import six
from django_tables2 import tables
from tenacity import retry, wait_exponential, stop_after_attempt


logger = logging.getLogger(__name__)


def rgetattr(obj, attr, *args):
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
    Based on django_tables2.templatetags.render_table. Given a fully populated context, returns the rendered HTML
    for the django_tables2 table.

    Useful for AJAX calls that only need to update the table's content.
    :param context: Django context. Must contain a fully initialized 'table' object (either the queryset of results to
                    display in the table or a tables.TableBase object).
    :param request: The request object for rendering the table.
    :param template_name: Optional - can be used to override the tables2 html template that should be used to render
                          the table.
    :return: The django_tables2 HTML fragment - should be equivalent to the output returned by the 'render_table'
             template tag.
    """
    table = context.get("table")

    if isinstance(table, tables.TableBase):
        pass
    elif hasattr(table, "model"):
        queryset = table

        table = tables.table_factory(model=queryset.model)(queryset, request=request)
    else:
        klass = type(table).__name__
        raise ValueError("Expected table or queryset, not {}".format(klass))

    if template_name is None:
        template_name = table.template_name

    if isinstance(template_name, six.string_types):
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


def render_value(value, is_cash_value=False):
    """
    Add thousands separator and set precision for decimal values to be rendered in the table.
    :param value: The value being rendered in the current column.
    :param is_cash_value: Whether formatting should be applied for displaying cash values.
    :return: The value with thousands separator added, and two decimals for cash values.
    """
    if is_cash_value:
        return "{:0,.2f}".format(value)

    return "{:0,.0f}".format(value)


def delay_to_market_hours(market_open_offset=0, market_close_offset=0):
    """
    Utility method for scheduling Dramatiq tasks.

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

    now = datetime.now()

    if now.isoweekday() in [6, 7]:
        # Weekend, wait until next Monday
        market_open = now + timedelta(days=8 - now.isoweekday())
    else:
        # Market should be open today
        # TODO: cater for public holidays?
        market_open = now

    # Factor in offsets.
    market_open = market_open.replace(
        hour=open_hour, minute=open_minute
    ) + timedelta(milliseconds=market_open_offset)

    market_close = market_open.replace(
        hour=close_hour, minute=close_minute
    ) + timedelta(milliseconds=market_close_offset)

    if market_open <= now <= market_close:
        # Intra day, don't wait
        return 0

    if now < market_open:
        # Too early, wait until market opens
        return market_open.timestamp() - now.timestamp()

    if now > market_close:
        # Missed it, market already closed!
        if now.isoweekday() == 5:
            # Friday, wait until next Monday
            market_open += timedelta(days=3)
        else:
            # Wait until market opens tomorrow
            market_open += timedelta(days=1)

        return market_open.timestamp() - now.timestamp()
