from django.contrib.auth.models import AbstractUser
from django.db import models
from django.urls import reverse
from django.utils.translation import ugettext_lazy as _
from model_utils import Choices


class User(AbstractUser):
    SECURITY_QUESTIONS = Choices(
        "What city were you born in?",
        "What is the name of your first pet?",
        "What is the make of your first car?",
        "What is your favourite sport?",
        "What is your mother's maiden name?",
    )

    # First Name and Last Name do not cover name patterns
    # around the globe.
    name = models.CharField(_("Name of User"), blank=True, max_length=255)

    security_question = models.CharField(
        choices=SECURITY_QUESTIONS,
        default=next(iter(SECURITY_QUESTIONS)),
        max_length=255,
    )

    security_answer = models.CharField(max_length=255)

    force_password_reset = models.BooleanField(default=False)

    def get_absolute_url(self):
        return reverse("users:detail", kwargs={"username": self.username})
