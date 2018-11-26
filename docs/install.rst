Install
=======

Database
--------

* Donwload and install postgress: https://www.postgresql.org/download/.

* Optional: `upgrade pgadmin 4 <https://www.pgadmin.org>`_ to the latest available version.

Run pgadmin4 and confirm that you can access the database administration dashboard from your browser.

* Create a new database using the pgadmin4 interface.


redis
-----

* Install redis: https://redis.io (**Note** homebrew packages are available for OSX).

* Confirm that the redis server starts successfully by running::

    $ redis-server /usr/local/etc/redis.conf


Celery
------

This app comes with Celery.

To run a celery worker:

.. code-block:: bash

    cd atrade_backend
    celery -A atrade_backend.taskapp worker -l info

Please note: For Celery's import magic to work, it is important *where* the celery commands are run. If you are in the same folder with *manage.py*, you should be right.


Email Server
------------

In development, it is often nice to be able to see emails that are being sent from your application. If you choose
to use `MailHog`_ (**note:** homebrew packages are available for OSX) when generating the project, a local SMTP server with a web interface will be available.


To start the service type the following::

    $ Mailhog

This will start an email server that listens on ``127.0.0.1:1025`` in addition to starting your Django project and a watch task for live reload.

To view messages that are sent by your application, open your browser and go to ``http://127.0.0.1:8025``

The email server can be shut down with Ctrl+C.

.. _mailhog: https://github.com/mailhog/MailHog


Sentry
------

Sentry is an error logging aggregator service. You can sign up for a free account at  https://sentry.io/signup/?code=cookiecutter  or download and host it yourself.
The system is setup with reasonable defaults, including 404 logging and integration with the WSGI application.

You must set the DSN url in production.


Install dependencies
--------------------

It is recommended to install the python dependencies in a virtual environment (`virtualenwrapper <http://virtualenvwrapper.readthedocs.io/en/latest/>`_ might be handy)::

    $ pip install -r requirements/<deployment.txt>


where ``deployment.txt`` is one of ``local`` for development, ``staging`` for the test / integration environment, or
``production`` for production deployments.


Configuration
-------------

Now that everything is installed, the application can be configured as described below.

Environment variables
^^^^^^^^^^^^^^^^^^^^^

Environment variables can be set at operating system level, or using ``.env`` files (recommended)::

    DATABASE_URL=postgres://<username>:<password>@<host>:<port>/<database_name>
    REDIS_URL=redis://localhost:6379/0
    SENTRY_DSN=<DSN for the Sentry monitoring service>

    CLICKATELL_API_ENDPOINT=<the Clickatell REST API endpoint for web service calls>
    CLICKATELL_API_KEY=<Clickatell API key>

    ZANIBAL_BACKEND_URL=<the base URL of the Zanibal backend system to use>
    ZANIBAL_API_ENDPOINT=<the Zanibal REST API endpoint for web service calls>
    ZANIBAL_API_USERNAME=<username for REST API calls>
    ZANIBAL_API_PASSWORD=<password for REST API calls>

    REGISTRY_API_HOST=<IP address or host name of the registry server>
    REGISTRY_API_PORT=<port number for API calls>
    REGISTRY_API_ENDPOINT=<the base URL for REST API endpoints on the Registry backend system>
    REGISTRY_API_USERNAME=<password for REST API calls>
    REGISTRY_API_PASSWORD=<password for REST API calls>

    EMAIL_HOST=smtp.office365.com
    EMAIL_PORT=587
    EMAIL_HOST_USER=portal@atrade.co.za
    EMAIL_HOST_PASSWORD=<password for the account used for email correspondence>
    EMAIL_USE_TLS=True

    MARKET_OPEN=9:00
    MARKET_CLOSE=16:00


Multi-tenant domains
^^^^^^^^^^^^^^^^^^^^^

In order to simulate multiple tenants in the development environment, you will need to add additional entries to your
hosts file (e.g. /etc/hosts on OSX and Linux):

    $ 127.0.0.1	dev.backend.atrade.co.za


Migrations
^^^^^^^^^^

* Ensure that you have activated the virtual environment for your project (see: `installation guide <https://virtualenvwrapper.readthedocs.io/en/latest/install.html>`_.)::

    $ workon <project_name>

* Temporarily disable multi-tenant static files to be able to build migrations (see: https://github.com/tomturner/django-tenants/issues/188)::

    $ comment out "django_tenants.staticfiles.finders.TenantFileSystemFinder" in base.py
    $ comment out CURRENT_SCHEMA_TO_SERVER_STATICFILES = "public" in local.py

* Run the Django migrations (you can delete any previously generated migrations by running utility/reset_migrations.sh)::

    $ python manage.py makemigrations
    $ manually correct atrade_backend/clients/migrations/0002_* by moving 'identifiertype' definitions to top.
    $ python manage.py migrate_schemas --shared

* Create the first tenant, using the domain(s) defined in /etc/hosts above when prompted for a 'domain'::

    $ python manage.py create_tenant

* Add the tenant's domain name to the ALLOWED_HOSTS setting, e.g.::

    $ ALLOWED_HOSTS = ["localhost", "0.0.0.0", "127.0.0.1", "new_tenant_domain_name"]

* Create the first database admin user::

    $ python manage.py create_tenant_superuser

* Populate the database with some initial configuration entries::

    $ utility/init_db.sh

* Uncomment the two lines related to the tenant static file finders above.
