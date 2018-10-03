from tenacity import wait_none, stop_after_attempt

from ..utils import tenacious_action, tenacious_get, _tenacious_check_connection

# Disable tenaticy retries for testing purposes. See: https://github.com/jd/tenacity/issues/106
tenacious_get.retry.wait = wait_none()
tenacious_get.retry.stop = stop_after_attempt(1)

tenacious_action.retry.wait = wait_none()
tenacious_action.retry.stop = stop_after_attempt(1)

_tenacious_check_connection.retry.wait = wait_none()
_tenacious_check_connection.retry.stop = stop_after_attempt(1)
