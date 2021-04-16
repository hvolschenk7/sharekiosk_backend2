# ShareKiosk Backend

ShareKiosk Backend Application

[![Python package](https://github.com/a-trade-brokerage/sharekiosk_backend/workflows/Python%20package/badge.svg)](https://github.com/a-trade-brokerage/sharekiosk_backend/actions?query=workflow%3A%22Python+package%22)
[![Codecov](https://img.shields.io/codecov/c/github/a-trade-brokerage/sharekiosk_backend?token=NAm9c8nmjG)](https://codecov.io/gh/a-trade-brokerage/sharekiosk_backend)
[![Built with Cookiecutter Django](https://img.shields.io/badge/built%20with-Cookiecutter%20Django-ff69b4)](https://github.com/pydanny/cookiecutter-django/)
[![Code style:black](https://img.shields.io/badge/code%20style-black-black)](https://pypi.org/project/black)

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
- [Installation guide](docs/install.md)
- [Server installation notes](docs/Server%20installation%20notes.pdf)
- [Deployment steps](docs/deploy.md)
