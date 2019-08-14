from django.urls import reverse, resolve

import faker


def test_media():
    fake_path = f"/public{faker.Faker().file_path()}"

    assert (
        reverse("core:media", kwargs={"file_path": fake_path}) == f"/media/{fake_path}"
    )
    assert resolve(f"/media/{fake_path}").view_name == "core:media"
