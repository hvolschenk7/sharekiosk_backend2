# ShareKiosk Backend

ShareKiosk Backend Application

[![Build Status](https://travis-ci.com/pallidus-fintech/sharekiosk_backend.svg?token=G2ch2AQkqKYBZmhoCpFq&branch=develop)](https://travis-ci.com/pallidus-fintech/sharekiosk_backend)
[![codecov](https://codecov.io/gh/pallidus-fintech/sharekiosk_backend/branch/develop/graph/badge.svg?token=NAm9c8nmjG)](https://codecov.io/gh/pallidus-fintech/sharekiosk_backend)
[![Built with Cookiecutter Django](https://img.shields.io/badge/built%20with-Cookiecutter%20Django-ff69b4.svg)](https://github.com/pydanny/cookiecutter-django/)
[![Code style:black](https://img.shields.io/badge/code%20style-black-000000.svg)](https://pypi.org/project/black/)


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
