#!/bin/bash

# Populate the database with the minimum required configuration settings.

python3 manage.py tenant_command loaddata \
sharekiosk_backend/auth/fixtures/groups.json \
sharekiosk_backend/clients/fixtures/bank.json \
sharekiosk_backend/clients/fixtures/client_group.json \
sharekiosk_backend/clients/fixtures/identifier_type.json \
sharekiosk_backend/clients/fixtures/document_type.json \
sharekiosk_backend/fees/fixtures/vat.json \
sharekiosk_backend/fees/fixtures/stt.json \
sharekiosk_backend/fees/fixtures/ipl.json \
sharekiosk_backend/fees/fixtures/exchange_fee.json \
sharekiosk_backend/fees/fixtures/broker_commission.json \
sharekiosk_backend/market/fixtures/public_holidays.json \
sharekiosk_backend/explorer/fixtures/query.json
