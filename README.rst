A-Trade Backend
===============

A-Trade Backend Application

.. image:: https://img.shields.io/badge/built%20with-Cookiecutter%20Django-ff69b4.svg
     :target: https://github.com/pydanny/cookiecutter-django/
     :alt: Built with Cookiecutter Django


Test coverage
^^^^^^^^^^^^^

To run the tests, check your test coverage, and generate an HTML coverage report::

    $ coverage run -m pytest
    $ coverage html
    $ open htmlcov/index.html

Starting the application
~~~~~~~~~~~~~~~~~~~~~~~~

Ensure that redis is running (``redis-server /usr/local/etc/redis.conf``) and then start the application by running
``python manage.py runserver``.
