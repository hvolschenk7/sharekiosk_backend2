# Deploy

## Deployment checklist

Django has a handy [checklist](https://docs.djangoproject.com/en/dev/howto/deployment/checklist/) for checking system
deployments.

- Collect static files into the directory where they will be served by nginx:

    ```bash
    python manage.py collectstatic_schemas --schema=public
    ```

- Reset the django-cacheops cache::

    ```bash
    python manage.py invalidate all
    ```

- Configure `django.contrib.site` using the django administration console. The domain name of the `Sites` object needs
to correspond with the domain of the site that the application is being deployed to (e.g. atrade.co.za).

## Starting

To start the application, make sure that the required services are running before starting the webserver::

```bash
systemctl start redis
systemctl start nginx
supervisorctl start apscheduler
supervisorctl start dramatiq
supervisorctl start sharekiosk_backend
```

## Maintenance mode

Taking the webserver down for unscheduled maintenance or due to issues with one of the partner systems:

1. Rename ``staticfiles/maintenance_off.html`` to ``staticfiles/maintenance_on.html``. This will cause all requests to
be redirected to the static maintenance notification page.

2. Stop the webserver with ``supervisorctl stop sharekiosk_backend``.

3. Once the maintenance has been completed, rename ``staticfiles/maintenance_off.html`` back to
``staticfiles/maintenance_on.html`` and start the webserver with ``supervisorctl start sharekiosk_backend``.
