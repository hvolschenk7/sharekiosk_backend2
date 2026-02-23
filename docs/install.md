# Installation

These are the basic installation steps to follow for getting a ShareKiosk instance up and running.

The following material has not been checked into version control as it contains confidential server and configuration
related settings. Please request copies from your project team leader:

  - 'server installation' mindmap.

  - A sample `.env` environment variable file for configuring the application.

## Server Install

- Follow the above Mindmap, starting at the 12:00 position and moving clockwise

## Local Install

The local installation steps for *nix-based operating systems are very similar to that of a server installation detailed
in the MindMap, in particular:

  - 3: Clone backend project repository

  - 6: Installing Python using [pyenv](https://github.com/pyenv/pyenv) (optional)

  - 8: Configure backend (excluding the crontab configuration)

  - 9: Database setup (excluding setting up automated backups)

If you want to use Docker or another operating system then it should be possible to derive the installation steps for
your platform from the details provided above.

## Supplementary Information

The following supplementary information might be of use if you are new to installing web applications based on the
Django web framework.

### Database

- Download and install postgress: https://www.postgresql.org/download/.

- Optional: [upgrade pgadmin 4](https://www.pgadmin.org) to the latest available version.

- Run ``pgadmin4`` and confirm that you can access the database administration dashboard from your browser.

- Create a new database using the pgadmin4 interface.

- Download and install pgbouncer: https://pgbouncer.github.io

- Install psycopg (required by django-tenants). This step is OS-dependent - see: http://initd.org/psycopg/docs/install.html#build-prerequisites
  for details. A binary should be available for most systems that can be installed with: ``pip install -U psycopg2``


### redis

The project relies on separate redis instances for caching (``django-cacheops``, migration logs), WTFIX, and various
background processing queues (using ``Dramatiq``) running on different ports.

- Install redis: https://redis.io (**Note** homebrew packages are available for OSX).

- Create three Redis instances, one each for ``sharekiosk``, ``wtfix``, and ``dramatiq``: https://medium.com/@MauroMorales/running-multiple-redis-on-a-server-472518f3b603

- Follow the instructions shown at the top of ``cat /lib/systemd/system/redis-server@.service`` substituting ‘myname’
  for ``sharekiosk``, ``wtfix``, and ``dramatiq``.

- Configure the ``cache`` Redis instance as a LRU cache: https://redis.io/topics/lru-cache

- Confirm that the redis server instances start successfully by running:

    ```bash
    systemctl enable redis-server@sharekiosk.service; systemctl start redis-server@sharekiosk.service;
    systemctl enable redis-server@dramatiq.service; systemctl start redis-server@dramatiq.service;
    systemctl enable redis-server@wtfix.service; systemctl start redis-server@wtfix.service
    ```


### Email Server

In development, it is often nice to be able to see emails that are being sent from your application. If you choose
to use [MailHog](https://github.com/mailhog/MailHog) (**note:** homebrew packages are available for OSX) when generating
the project, then a local SMTP server with a web interface will be available.


- To start the service type the following:

    ```bash
    Mailhog
    ```

- This will start an email server that listens on ``127.0.0.1:1025`` in addition to starting your Django project and a
  watch task for live reload.

- To view messages that are sent by your application, open your browser and go to ``http://127.0.0.1:8025``

- The email server can be shut down with Ctrl+C.


### Sentry

Sentry is an error logging aggregator service. You can sign up for a free account at https://sentry.io/signup/?code=cookiecutter
or download and host it yourself. The system is setup with reasonable defaults, including 404 logging and
integration with the WSGI application.

You **must** set the DSN url in production (refer to the `SENTRY_DSN` setting in your ``.env`` file).


### Dependencies

It is recommended to install the python dependencies in a virtual environment ([virtualenwrapper](http://virtualenvwrapper.readthedocs.io/en/latest/) might be handy):

    pip install -r requirements/<deployment.txt>


where ``deployment.txt`` is one of ``local`` for development, ``staging`` for the test / integration environment, or
``production`` for production deployments.


### Configuration

Now that everything is installed, the application can be configured as described below.

- Generate a new secret key and set it in the `DJANGO_SECRET_KEY` configuration or environment variable:

    ```bash
    python manage.py shell -c 'import secrets; print(secrets.token_hex(24))'
    ```

- Environment variables can be set at operating system level, or using ``.env`` files (recommended):
    ```bash
    # Base
    # ------------------------------------------------------------------------------
    REDIS_CACHE_URI=redis://localhost:6379/0
    REDIS_TASK_QUEUE_URI=redis://localhost:6380/0

    SENTRY_DSN=https://4f9aa313141445ef973a2a8e0eaec8f1@sentry.io/1260781

    CLICKATELL_API_ENDPOINT=https://platform.clickatell.com
    CLICKATELL_API_KEY=

    DATABASE_USER=<username>
    DATABASE_PASSWORD=<password>

    EMAIL_HOST=
    EMAIL_PORT=
    EMAIL_HOST_USER=
    EMAIL_HOST_PASSWORD=
    EMAIL_USE_TLS=True

    MARKET_OPEN=09:00
    MARKET_CLOSE=16:00

    # Staging
    # ------------------------------------------------------------------------------

    DJANGO_SETTINGS_MODULE=config.settings.staging
    DJANGO_SECRET_KEY=
    DJANGO_EMAIL_SUBJECT_PREFIX=[ShareKiosk Backend]

    REGISTRY_API_HOST=
    REGISTRY_API_PORT=
    REGISTRY_API_ENDPOINT=/brokerapi/api/brokerapi
    REGISTRY_API_USERNAME=
    REGISTRY_API_PASSWORD=

    # WTFIX
    WTFIX_SETTINGS_MODULE = config.settings.wtfix.local
    REDIS_WTFIX_URI=redis://localhost:6381/0

    HOST=
    PORT=

    SENDER_COMP_ID=
    TARGET_COMP_ID=

    USERNAME=
    PASSWORD=
    REGISTRY_TRANSACTION_DAYS=
    GCP_BUCKET_NAME=
    ```

### Multi-tenant domains

In order to simulate multiple tenants in the development environment, you will need to add additional entries to your
hosts file (e.g. in `/etc/hosts` on OSX and Linux):

    127.0.0.1	dev.backend.atrade.co.za, tenant-1.backend.atrade.co.za, tenant-2.backend.atrade.co.za


### Migrations

- Ensure that you have activated the virtual environment for your project (see: [installation guide](https://virtualenvwrapper.readthedocs.io/en/latest/install.html)):

    ```bash
    workon <project_name>
    ```

    > **DEV ONLY**: Temporarily disable multi-tenant static files to be able to build migrations (see: https://github.com/tomturner/django-tenants/issues/188):

- comment out `django_tenants.staticfiles.finders.TenantFileSystemFinder` in base.py

    > **DEV ONLY**: Create the Django migrations (you can delete any previously generated migrations by running ``utility/reset_migrations.sh``):

    ```bash
    python manage.py makemigrations
    ```

- Run the migrations:

    ```bash
    python manage.py migrate_schemas --shared
    ```

- Create the first tenant (should be 'public'), using the domain(s) defined in ```/etc/hosts``` above when prompted for a 'domain'.

    > When prompted, enter the values below:
    > - schema name: public
    > - start (leave blank to use '2018-12-11'): 2017-01-01
    > - end:
    > - name: A-Trade
    > - registry broker ID: A_TRADE
    > - exchange broker ID: 11339
    > - broker socgen number: 01N5725830000
    > - home page URL: http://atrade.co.za
    > - trading portal URL: https://test.platform.atrade.co.za
    > - email confirmation URL: https://test.platform.atrade.co.za/page,Guest.VerifyEmailFromKey?key=%s
    > - support email: general@atrade.co.za
    > - support phone number: +27870953359
    > - domain: test.backend.atrade.co.za  # <-> - should be the same as the FULL hostname on the server
    > - is primary (leave blank to use 'True'):

    ```bash
    python manage.py create_tenant
    ```

- Add the tenant's domain name to the `ALLOWED_HOSTS` setting, e.g.:

    ```bash
    ALLOWED_HOSTS = ["localhost", "0.0.0.0", "127.0.0.1", "<new_tenant's_domain_name>"]
    ```

- Create the first database `admin` user:

    ```bash
    python manage.py create_tenant_superuser
    ```

- Populate the database with some initial configuration entries:

    ```bash
    utility/init_db.sh
    ```

    > **DEV ONLY**: Uncomment the line related to the tenant static file finders above.

- **NOTE:** It is not possible to assign permissions to user groups via fixtures as the permission primary keys might
  differ between Django deployments and versions. Once the groups have been created, the permissions need to be
  assigned manually - see the [group permissions matrix](group_permissions.xslx) for details.
