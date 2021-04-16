Architecture
============

The main components of the ShareKiosk application are outlined in the below diagram:

.. figure:: img/high_level_architecture.png

* ShareKiosk Backend: The backend web application, built using the `Django <https://www.djangoproject.com>`_ web
  framework.

* ShareKiosk Client Portal: The web portal that clients use to access their portfolio information and place trade
  orders. This is essentially a `legacy` user interface that we inherited from the previous implementation provided by
  `Zanibal <http://www.zanibal.com>`_.

  The ShareKiosk Portal is based on the `PRADO <http://www.pradoframework.net>`_ PHP web framework, which was quite
  popular in the early 2000's. The Zanibal implementation has since been converted to a mobile-first UI based on
  `Bootstrap <https://getbootstrap.com>`_ and cleaned up substantially.

  But replacing PRADO with a more modern UI framework, like Vue or React, is probably long overdue.

* We use a `Postgres <https://www.postgresql.org>`_ database. Support has been built in to host multiple tenants (i.e.
  brokers) on the same platform using Postgres schemas and `django-tenants <https://django-tenants.readthedocs.io/en/latest>`_.

* There are three different `Redis <https://redis.io>`_ data stores used by different services:
    - REDIS_CACHE_URI: A fixed-size LRU cache. Mainly used by `django-cachalot <https://django-cachalot.readthedocs.io/en/latest>`_
      to speed up database queries.
    - REDIS_WTFIX_URI: Used by `WTFIX <https://github.com/jcass77/WTFIX>`_ to temporarily store all FIX messages that
      are sent or received.
    - REDIS_TASK_QUEUE: Used by the `Dramatiq <https://dramatiq.io>`_ background task processing library. This data
      store is also used to pass references to FIX messages between WTFIX and Dramatiq for further processing in the
      background.

* All communication with the exchange's FIX servers and registry API's is done asynchronously via Dramatiq.
