#!/bin/bash

# Completely remove all migrations - probably only a good idea if you also plan on wiping the database to start with
# a clean new instance.

find . -path "*/migrations/*.py" -not -name "__init__.py" -not -path "*/contrib/sites/*" -delete
find . -path "*/migrations/*.pyc" -not -path "*/contrib/sites/*" -delete
