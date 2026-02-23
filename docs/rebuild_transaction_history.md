# Rebuild all order transaction history from 4AX

These are the steps to be followed in order to overwrite all local order transaction history with data from the exchange
system. It should only be necessary in very unusual circumstances (e.g. the exchange changed the history without
updating transaction timestamps or transmitting trade correction messages).

**NB:** before starting the rebuild, check if there are any Dramatiq actors that have been enqueued (e.g. orders that
are to be submitted to the market when it opens). If so then these tasks will have to be completed manually as all of
the scheduled Dramatiq tasks will be deleted as part of the rebuild!!!

1. Log on to the ShareKiosk backend system via `ssh`.

2. Ensure that all services are stopped:

```bash
supervisorctl stop all
```

3. Switch to locmem email backend to prevent email messages from being delivered to end users.

```
# Uncomment DJANGO_EMAIL_BACKEND to disable email sending.
DJANGO_EMAIL_BACKEND=django.core.mail.backends.locmem.EmailBackend
```

4. Disable Clickatell integration to prevent SMS text messages from being delivered to end users.

```
# Comment out CLICKATELL_API_KEY to disable SMS sending.
# CLICKATELL_API_KEY=-9rice9nT1KIp9QpmfqN6w==
```

5. Optional: in addition to (3) and (4) above, you can also deploy a version of the source code that have the relevant
   portions of the source code commented out to prevent email and SMS delivery all together. This will be faster as
   Dramatiq will not have to honour the rate limits that have been set for the various actors that are responsible for
   email / SMS delivery. Also temporarily increase `FIX_MSG_SAVE_TIMEOUT` to allow longer run times for relevant
   Dramatiq actors.

6. Delete all historical fee and execution report data, as well as the Dramatiq task history (to make the task history
   easier to interrogate later):

```bash
workon sharekiosk_backend
./manage.py shell
```
```python
from sharekiosk_backend.market.models_import_conflicts import Fee
from sharekiosk_backend.market.models_import_conflicts import ExecutionReport
from django_dramatiq.models import Task

Fee.objects.all().delete()
ExecutionReport.objects.all().delete()
Task.tasks.all().delete()
```

7. Clear cacheops cache to ensure that no stale entries are served up by django-cacheops:

```bash
./manage.py invalidate all
```

8. Clear the other Redis caches as well:

```bash
redis-cli -s /var/run/redis-sharekiosk/redis-server.sock flushall;redis-cli -s /var/run/redis-dramatiq/redis-server.sock flushall;redis-cli -s /var/run/redis-wtfix/redis-server.sock flushall
```

9. Make sure that we have the most recent registry data:

```bash
./manage.py get_accounts
./manage.py get_positions
./manage.py get_transactions
./manage.py get_encumbrances
```

10. Remove WTFIX session ID files:

```bash
rm order_router.sid
rm market_data.sid
```

11. Make sure that the `ORDER_HISTORY_TIMEFRAME` configuration setting is set to `0` so that the entire order history
    will be retrieved.

12. Start the market data and order management servers:

```bash
supervisorctl start market_data
supervisorctl start order_management
```

13. Monitor the Dramatiq `process_*` actors to see when the transactions have all been processed: Django Admin ->
    Django Dramatiq -> Tasks. As soon as these actors are in state `Done`:

    * Run `supervisorctl stop all` to stop all services
    * Perform steps 7, 8, and 10 again to prepare the system for a new session connection
    * Set the `ORDER_HISTORY_TIMEFRAME` config parameter to `4` to refresh history for the last four weeks by default.
    * Start the supervisorctl processes up again one by one.

14. Log on to the ShareKiosk backend and confirm Fees and ExecutionReports have all been loaded.

15. If the Dramatiq Task log does not show any new actors being started to send emails / text messages then it is safe
    to re-enable email sending and the Clickatell integrations and restart the supervisor services one more time.
