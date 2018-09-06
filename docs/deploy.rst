Deploy
======

Deployment checklist
--------------------

Django has a handy `checklist <https://docs.djangoproject.com/en/dev/howto/deployment/checklist/>`_ for checking system deployments.

* Collect static files into directory where they will be served by nginx::

    $ python manage.py collectstatic

Maintenance mode
----------------

Taking the webserver down for down for unscheduled maintenance or due to issues with one of the partner systems:

1. Rename ``staticfiles/maintenance_off.html`` to ``staticfiles/maintenance_on.html``. This will cause all requests to
be redirected to the static maintenance notification page.

2. Stop the webserver with ``supervisorctl stop atrade_backend``.

3. Once the maintenance has been completed, rename ``staticfiles/maintenance_off.html`` back to
``staticfiles/maintenance_on.html`` and start the webserver with ``supervisorctl start atrade_backend``.
