# Upgrade system on operating system level

These are the steps to be followed in order to overwrite upgrade the system at an operating system level.

1. Stop all services with `supervisorctl stop all`

2. Ensure that the ShareKiosk backend virtual environment is active with `workon sharekiosk_backend`.

3. Upgrade dependencies with `pip install -U -r requirements/<environment>.txt`

4. Run migrations with `./manage.py migrate_schemas --shared`.

5. Collect / deploy static files with `./manage.py collectstatic_schemas`.

6. Get the current IP routing tables and store the output somewhere safe for later use:

    * `ip route show > ip_route.bak`
    * `ip route show table 220 > ip_route_table_220.bak`

7. Upgrade the operating system with `apt update; apt upgrade`. Perform a reboot when done.

8. Log in with ssh again and stop all services with `supervisorctl stop all`. Edit the IP routing tables to ensure that
   the configuration is exactly the same as before the upgrade.

9. Restart the IPSEC and VPN connections with:
     * `ipsec restart; swanctl -s; swanctl -r; swanctl -c`
     * `swanctl -i -c 4ax-registry`
     * `swanctl -i -c 4ax-exchange`

10. Start all services again using supervisorctl.
