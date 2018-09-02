#!/bin/bash

find . -path "*/migrations/*.py" -not -name "__init__.py" -not -path "*/contrib/sites/*" -delete
find . -path "*/migrations/*.pyc" -not -path "*/contrib/sites/*" -delete
