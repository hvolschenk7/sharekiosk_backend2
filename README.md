# ShareKiosk Backend

[![Python package](https://github.com/a-trade-brokerage/sharekiosk_backend/workflows/Python%20package/badge.svg)](https://github.com/a-trade-brokerage/sharekiosk_backend/actions?query=workflow%3A%22Python+package%22)
[![Codecov](https://img.shields.io/codecov/c/github/a-trade-brokerage/sharekiosk_backend?token=NAm9c8nmjG)](https://codecov.io/gh/a-trade-brokerage/sharekiosk_backend)
[![Built with Cookiecutter Django](https://img.shields.io/badge/built%20with-Cookiecutter%20Django-ff69b4)](https://github.com/pydanny/cookiecutter-django/)
[![Code style:black](https://img.shields.io/badge/code%20style-black-black)](https://pypi.org/project/black)

ShareKiosk Backend is the backend administration platform for the 'ShareKiosk' suite of web applications (the other
major component being the [ShareKiosk Portal](https://github.com/a-trade-brokerage/sharekiosk-portal)).

## Getting Oriented

- Take a look at the high level [architecture](docs/architecture.md) diagram to get a feel for the major components that
  the application consists of.
- We have compiled some guidelines for [installing](docs/install.md) the application locally.
- Notes for configuring a server installation are available in PDF and [MindNode](https://mindnode.com/) format:
  - [server_installation.pdf](docs/mindmaps/server_installation.pdf)
  - [server_installation.mindnode](docs/mindmaps/server_installation.mindnode)
- You will also need to set up an IPSec tunnel to the 4AX servers:
  - [4AX_ipsec_tunnel_config.pdf](docs/mindmaps/4AX_ipsec_tunnel_config.pdf)
  - [4AX_ipsec_tunnel_config.mindnode](docs/mindmaps/4AX_ipsec_tunnel_config.mindnode)
- There is a [checklist](docs/deploy.md) for doing deployments.

## Test coverage

To generate static files for the `test` tenant, run the tests, check your test coverage, and generate an HTML coverage report:

```bash
python manage.py collectstatic_schemas --schema=test
coverage run -m pytest
coverage html
open htmlcov/index.html
```

## Starting the application

Ensure that redis is running (``redis-server /usr/local/etc/redis.conf``) and then start the application by running ``python manage.py runserver``.


## Project resources

- [Changelog](docs/changelog.md)
