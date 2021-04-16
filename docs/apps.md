# Application Components

The ShareKiosk data model consists of the following main application components:

- [Users](img/users_visualized.png?raw=true): contains all user-related information. Also deals with authentication.

- [Brokers](img/brokers_visualized.png?raw=true): can be used to configure multiple tenants on the same system (see [django-tenants](https://django-tenants.readthedocs.io/en/latest)
  for more information).

- Clickatell: contains REST API integration points to the [clickatell](https://www.clickatell.com) Short Messaging
  Service (SMS). The remaining balance can be seen on the 'Workflow' tab when viewing any client record:![clickatell](img/clickatell_balance.png)

- [Clients](img/clients_visualized.png?raw=true): contains all client-related information. Different implementations are
  available for various juristic person types:
    - Individuals
    - Companies
    - Trusts

  Clients can also submit their own orders via the `MarketOrder` class. `MarketOrder` is encapsulated in the `clients`
  application, as opposed to the `market` application, in order to de-couple the implementation and pave the way for
  supporting other exchanges in the future.

- [Comments](img/comments_visualized.png?raw=true): based on [django-comments](https://django-contrib-comments.readthedocs.io/en/latest/index.html)
  and used to maintain an audit log of all changes that are made to client-related models.

- Core: contains various utilities and abstract base models that can be used system-wide.

- Dashboards: the dashboards that can be seen on the landing page of the ShareKiosk application: ![dashboard](img/dashboard.png)

- Explorer: configuration files for a handful of reports created with [django-sql-explorer](https://github.com/groveco/django-sql-explorer).

- [Fees](img/fees_visualized.png?raw=true): database tables to store broker- and exchange-related fees that apply to
  trades.

- [Market](img/market_visualized.png?raw=true): everything related to establishing FIX connections, sending or
  receiving market-related information, submitting orders, etc.

- [Registry](img/registry_visualized.png?raw=true): used to sync local records with the exchange's registry. Contains
  account, position, and transaction records for all clients.
