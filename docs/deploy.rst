Deploy
======

Deployment checklist
--------------------

Django has a handy `checklist <https://docs.djangoproject.com/en/dev/howto/deployment/checklist/>`_ for checking system deployments.

* Generate a new secret key and set it in the DJANGO_SECRET_KEY configuration or environment variable::

    $ python manage.py shell -c 'import secrets; print(secrets.token_hex(24))'

* Collect static files into directory where they will be served by nginx::

    $ python manage.py collectstatic_schemas --schema=public

* Reset the django-cachalot cache::

    $ python manage.py invalidate_cachalot

* Configure 'django.contrib.site' using the django administration console. The domain name of the 'Sites' object needs to correspond with the domain of the site that the application is being deployed to (e.g. atrade.co.za).


Starting
--------

To start the application, make sure that the required services are running before starting the webserver::

    $ systemctl start redis
    $ systemctl start nginx
    $ python manage.py rundramatiq
    $ supervisorctl start atrade_backend

Maintenance mode
----------------

Taking the webserver down for down for unscheduled maintenance or due to issues with one of the partner systems:

1. Rename ``staticfiles/maintenance_off.html`` to ``staticfiles/maintenance_on.html``. This will cause all requests to
be redirected to the static maintenance notification page.

2. Stop the webserver with ``supervisorctl stop atrade_backend``.

3. Once the maintenance has been completed, rename ``staticfiles/maintenance_off.html`` back to
``staticfiles/maintenance_on.html`` and start the webserver with ``supervisorctl start atrade_backend``.
