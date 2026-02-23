# Shell Commands

A collection of handy shell scripts that can be used during development

## SSH
Log in to the various server instances

- Portal server: `ssh atrade@web01-prod.atrade.vtnx.net`
- Test backend: `ssh syw@atrade02.atrade.vtnx.net`
- Prod backend: `ssh syw@atrade01.atrade.vtnx.net`

## VPN Tunnels

Tunnel local connections through the staging server.

- Registry: `ssh -v -L localhost:9090:10.70.81.14:9090 -N syw@atrade02.atrade.vtnx.net`
- Market Data FIX server: `ssh -v -L localhost:25850:10.70.81.13:25850 -N syw@atrade02.atrade.vtnx.net`
- Order Management FIX server: `ssh -v -L localhost:25855:10.70.81.13:25855 -N syw@atrade02.atrade.vtnx.net`

## Database

Start [pgbouncer](https://www.pgbouncer.org/): `pgbouncer -q /usr/local/etc/pgbouncer.ini`.

If startup fails, check the logs with `cat /var/log/pgbouncer/pgbouncer.log`. You might need to create the directory
for the pid  file:`sudo mkdir /var/run/pgbouncer; sudo chown johncass /var/run/pgbouncer`

Exporting table contents to JSON fixture: `python manage.py dumpdata --indent 4 <app_name>.<model_name> > sharekiosk_backend/<app_name>/fixtures/<model_name>.json`

## Dramatiq

Start Dramatiq with `python manage.py rundramatiq`

Hard stop with `CTRL+Z`. Use `kill -9 'pgrep -f dramatiq'` if any of the worker processes hang.

## Redis

Start Redis data stores with:
- Cache: `redis-server /usr/local/etc/redis.conf`
- WTFIX: `redis-server /usr/local/etc/redis-wtfix.conf`
- Background task processing: `redis-server /usr/local/etc/redis-dramatiq.conf`

Flush the Redis data stores with `redis-cli -p 6379 flushall; redis-cli -p 6380 flushall; redis-cli -p 6381 flushall`

## DEV email

Start Mailhog simply by running `Mailhog`

## graphviz

- Generate graph for a single app: `./manage.py graph_models market -g -o market_visualized.png`
- Generate graph for full project: `./manage.py graph_models -a -g -o full_backend_visualized.png`
