Install
=========


Database
--------
* Install postgres: https://www.postgresql.org/download/

* Optionally `upgrade pgadmin 4 <https://www.pgadmin.org>`_ to latest version.

Run pgadmin4 and confirm that you can access the database administration dashoard from your browser.

* Create a new database using the pgadmin4 interface.


redis
-----

* Install redis: https://redis.io (**Note** homebrew packages are available for OSX).

* Confirm that the redis server stars successfully by running::

    redis-server /usr/local/etc/redis.conf


Install dependencies
--------------------

It is recommended to install the python dependencies in a virtual environment (`virtualenwrapper <http://virtualenvwrapper.readthedocs.io/en/latest/>`_ might be handy)::

    pip install -r requirements/<deployment.txt>


Configuration
-------------

Now that everything is installed, the application can be configured as described below.

Environment variables
^^^^^^^^^^^^^^^^^^^^^

Environment variables can be set at operating system level, or using ``.env`` files (recommended)::

    DATABASE_URL=postgres://<username>:<password>@<host>:<port>/<database_name>
    CELERY_BROKER_URL=redis://<host>:<port>/0

    ZANIBAL_API_USERNAME=<username>
    ZANIBAL_API_PASSWORD=<password>

Migrations
^^^^^^^^^^

* Ensure that you have activated the virtual environment for your project (see: https://virtualenvwrapper.readthedocs.io/en/latest/install.html)::

    workon <project_name>

* Run the Cookiecutter Django migrations::

    python manage.py migrate

* Create the first database admin user::

    python manage.py createsuperuser


Start the application by running ``python manage.py runserver``.

Development
-----------

* Install mailhog to test email messaging: https://github.com/mailhog/MailHog/ (**Note** homebrew packages are available for OSX).
