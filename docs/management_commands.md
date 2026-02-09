# Django management commands

ShareKiosk comes with a handful of custom Django administration commands. The commands are listed here and more
information can be obtained by running `python manage.py <command> --help`:

## Clients
  - `find_unset_estate_late_records` (one-off, retained for reference purposes)

## Core
  - `delete_old_job_executions` (scheduled to run automatically)
  - `delete_old_tasks` (scheduled to run automatically)
  - `runapscheduler` (start [django-apscheduler](https://github.com/jcass77/django-apscheduler) to schedule periodic tasks)
  - `set_fake_master_data` (used to align client data with limited anonymization that the exchange has implemented for production)

## Market
  - `check_mds_connection` (check VPN connection to market data server)
  - `check_oms_connection` (check VPN connection to order management server)

## Registry
  - `check_registry_connection` (check VPN connection to registry server)
  - `get_accounts` (registry API to retrieve all `Account` information)
  - `get_positions` (registry API to retrieve all `Position` information)
  - `get_transactions` (registry API to retrieve all `Transaction` information) - Due to the number of transactions, limit to only last 30 days
  - `get_encumbrances` (registry API to retrieve all `Encumbrances` information)
  - `show_cash_instruction_diffs` (debug: verify all cash instructions are in sync with the registry)
  - `show_security_holders_diffs` (debug: verify all client information are in sync with the registry)
  - `sync_pending_clients` (check if the registry has approved new client registrations yet. Scheduled to run
    automatically)
