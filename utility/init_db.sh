#!/bin/bash

# Populate the database with the minimum required configuration settings.

python3 manage.py tenant_command loaddata \
atrade_backend/auth/fixtures/groups.json \
atrade_backend/clients/fixtures/bank.json \
atrade_backend/clients/fixtures/client_group.json \
atrade_backend/clients/fixtures/identifier_type.json \
atrade_backend/clients/fixtures/document_type.json \
atrade_backend/fees/fixtures/vat.json \
atrade_backend/fees/fixtures/stt.json \
atrade_backend/fees/fixtures/exchange_fee.json \
atrade_backend/fees/fixtures/broker_commission.json \
atrade_backend/fees/fixtures/broker_commission.json \
atrade_backend/explorer/fixtures/query.json
