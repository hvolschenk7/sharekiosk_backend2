# Refreshing the Pre-Production system

These are the steps to be followed in order to refresh the pre-production system with a fresh copy of master
data from the production environment.

1. Log on to the pre-production system / staging server via `ssh`.

2. Ensure that all services are stopped:

```bash
supervisorctl stop all
```

3. On the pre-production system change the directory to the root directory of the project i.e the directory with manage.py and 
   activate the virtual environment and invalidate cacheops:
```bash
source venv/bin/activate
./manage.py invalidate all
```
4. Clear the redis cache:
```bash
redis-cli -s /var/run/redis-sharekiosk/redis-server.sock flushall;redis-cli -s /var/run/redis-dramatiq/redis-server.sock flushall;redis-cli -s /var/run/redis-wtfix/redis-server.sock flushall
```
5. Log-on to the production server. Drop the staging database (the production and staging databases are hosted on same server) - Be careful!:
```bash
psql -U postgres -h 127.0.0.1
DROP DATABASE `staging_database_name`;
CREATE DATABASE `staging_database_name` WITH OWNER postgres;
exit
```
6. Dump the database from Prod to a temporary location on Prod - current setup only has one database server i.e. staging
   and production share the same database instance / server (a reminder):

```bash
pg_dump -U postgres -h 127.0.0.1 -Fc `prod_database_name` > `database_dump_name_.sql`
```

7. Drop, re-create, and restore the database from the production backups:

```bash
systemctl stop bpbouncer
pg_restore -h 127.0.0.1 -U postgres -W -Fc -d `staging_database_name` < `database_dump_name_.sql`
```

6. Change broker settings to point to resources on the pre-production system (being careful to specify the correct
   `id` of the broker record that you want to change):

```bash
systemctl start pgbouncer
psql -U postgres -h 127.0.0.1
\c `staging_database_name`
UPDATE brokers_broker SET trading_url='https://test.platform.atrade.co.za' WHERE id=2;
UPDATE brokers_broker SET email_confirmation_url='https://test.platform.atrade.co.za/page,Guest.VerifyEmailFromKey?key=%s' WHERE id=2;
UPDATE brokers_domain SET domain='atrade-stage-pub.atrade.vtnx.net' WHERE id = 2;
```

7. Anonymize client data - (ssh into the staging server and navigate to the root directory of the project):

```bash
source venv/bin/activate
./manage.py set_fake_master_data
```

8. Start up the relevant services again using `supervisorctl`.


# For media sync not currently done  - kept here for future reference
1. Refresh all client FICA documents from the production backups:

```bash
rsync -avzP --delete -e "ssh -l <username> -p 223" <prod_ip>:/home/backups/site/<backup_date_folder>/media/ /var/www/html/atrade/test/sharekiosk_backend/sharekiosk_backend/media/
```
