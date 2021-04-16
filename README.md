# ShareKiosk Backend

[![Python package](https://github.com/a-trade-brokerage/sharekiosk_backend/workflows/Python%20package/badge.svg)](https://github.com/a-trade-brokerage/sharekiosk_backend/actions?query=workflow%3A%22Python+package%22)
[![Codecov](https://img.shields.io/codecov/c/github/a-trade-brokerage/sharekiosk_backend?token=NAm9c8nmjG)](https://codecov.io/gh/a-trade-brokerage/sharekiosk_backend)
[![Built with Cookiecutter Django](https://img.shields.io/badge/built%20with-Cookiecutter%20Django-ff69b4)](https://github.com/pydanny/cookiecutter-django/)
[![Code style:black](https://img.shields.io/badge/code%20style-black-black)](https://pypi.org/project/black)

ShareKiosk Backend is the backend administration platform for the 'ShareKiosk' suite of web applications (the other
major component being the [ShareKiosk Portal](https://github.com/a-trade-brokerage/sharekiosk-portal)).

## Getting oriented

- Take a look at the high level [architecture](docs/architecture.md) diagram to get a feel for the major components that
  the application consists of.
- This overview of some of the primary Django [applications](docs/apps.md) might help you better understand how
  ShareKiosk is structured and what the data model looks like.
- We have compiled some guidelines for [installing](docs/install.md) the application.
- Notes for configuring a server installation are available in PDF and [MindNode](https://mindnode.com/) format. Please
  request these from the project team leader.
- You will also need to set up an IPSec tunnel to the 4AX servers. Details available from your project team leader.
- There is a [checklist](docs/deploy.md) for doing deployments.

## Starting the application

- Ensure that all Redis instances are running
- Ensure that the VPN connections to the exchange servers are up. You can verify this by running:
  - `python manage.py check_registry_connection`
  - `python manage.py check_mds_connection`
  - `python manage.py check_oms_connection`
  ...and ensuring that all checks are green. If developing locally then you may have to tunnel through the pre-production
  server to reach the exchange servers (see the utility/open_*_tunnel.sh scripts for details).
- Start Dramatiq with `python manage.py rundramatiq`
- Start the ShareKiosk application with `python manage.py runserver`.

## Project resources

- [Changelog](docs/changelog.md)
- [Authorization Groups](docs/authorizations.md)
- [Management Commands](docs/management_commands.md)
- [Useful Shell Commands](docs/shell_commands.md)
- [Release Procedures](docs/releasing.md)
