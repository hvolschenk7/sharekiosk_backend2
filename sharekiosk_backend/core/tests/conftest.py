import shutil

import faker
import pytest
from datetime import datetime
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from tenacity import wait_none, stop_after_attempt

from ..utils import tenacious_action, tenacious_get, _tenacious_check_connection

from sharekiosk_backend.market.models import PublicHoliday

# Disable tenacity retries for testing purposes. See: https://github.com/jd/tenacity/issues/106
tenacious_get.retry.wait = wait_none()
tenacious_get.retry.stop = stop_after_attempt(1)

tenacious_action.retry.wait = wait_none()
tenacious_action.retry.stop = stop_after_attempt(1)

_tenacious_check_connection.retry.wait = wait_none()
_tenacious_check_connection.retry.stop = stop_after_attempt(1)


@pytest.fixture
def media_file(request):
    """
    Creates a temporary text file in the '/media' folder.
    """
    fake = faker.Faker()

    file_path = fake.file_path(extension="txt")[1:]
    saved_name = default_storage.save(file_path, ContentFile(fake.text()))

    def remove_file():
        shutil.rmtree(default_storage.location)

    request.addfinalizer(remove_file)

    return saved_name


@pytest.fixture
def christmas_public_holiday():
    """
    Create a temporary public holiday on December 25
    """

    christmas_day = datetime(2019, 12, 25, 9, 0, 0, 0)
    return PublicHoliday.objects.get_or_create(
        name="Test Christmas", date=christmas_day
    )


@pytest.fixture
def long_weekend_public_holidays():
    """
    Create a temporary public holiday on December 27 and December 30
    """

    before_weekend = datetime(2019, 12, 27, 9, 0, 0, 0)
    after_weekend = datetime(2019, 12, 30, 9, 0, 0, 0)

    before_weekend_holiday = PublicHoliday.objects.get_or_create(
        name="Test Before-Weekend Holiday", date=before_weekend
    )
    after_weekend_holiday = PublicHoliday.objects.get_or_create(
        name="Test After-Weekend Holiday", date=after_weekend
    )

    return before_weekend_holiday, after_weekend_holiday
