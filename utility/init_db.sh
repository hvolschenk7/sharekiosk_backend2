#!/bin/bash

# Populate the database with the minimum required configuration settings.

python3 manage.py loaddata \
atrade_backend/clients/fixtures/bank.json \
atrade_backend/clients/fixtures/client_group.json \
atrade_backend/clients/fixtures/identifier_type.json \
atrade_backend/clients/fixtures/juristic_person_type.json \
atrade_backend/clients/fixtures/document_type.json
