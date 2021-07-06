# Refreshing the Pre-Production system

These are the steps to be followed in order to refresh the pre-production system with a fresh copy of master
data from the production environment.

1. Log on to the pre-production system via `ssh`.

2. Ensure that all services are stopped:

```bash
supervisorctl stop all
```

3. Copy the database backups from Prod to a temporary location on Pre-Prod, for example:

```bash
scp -r -P 223 <username>@<prod_ip>:/home/backups/database/postgresql/<backup_date_folder> /home/<username>/tmp/backups/database
```

4. Refresh all client FICA documents from the production backups:

```bash
rsync -avzP --delete -e "ssh -l <username> -p 223" <prod_ip>:/home/backups/site/<backup_date_folder>/media/ /var/www/html/atrade/test/sharekiosk_backend/sharekiosk_backend/media/
```

5. Drop, re-create, and restore the database from the production backups:

```bash
systemctl stop bpbouncer
su - postgres
dropdb sharekiosk_backend
createdb sharekiosk_backend
pg_restore -C -d sharekiosk_backend /home/<username>/tmp/backups/database/<backup_date_folder>/sharekiosk_backend.custom
```

6. Change broker settings to point to resources on the pre-production system (being careful to specify the correct
   `id` of the broker record that you want to change):

```bash
systemctl start pgbouncer
su - postgres
psql
\c sharekiosk_backend
UPDATE brokers_broker SET trading_url='https://test.platform.atrade.co.za' WHERE id=2;
UPDATE brokers_broker SET email_confirmation_url='https://test.platform.atrade.co.za/page,Guest.VerifyEmailFromKey?key=%s' WHERE id=2;
UPDATE brokers_domain SET domain='test.backend.atrade.co.za' WHERE id = 2;
```

7. Anonymize client data:

```bash
workon sharekiosk_backend
./manage.py set_fake_master_data
```

8. Start up the relevant services again using `supervisorctl`.
