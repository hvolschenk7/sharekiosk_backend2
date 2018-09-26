#!/bin/bash

curl --header "Content-Type: application/json" \
  --request POST \
  --data '{"ClientID":"1116538","BrokerID":"3732492","TransactionTypeID":2}' \
  -k -u AtradeUser:Password1 \
  https://192.168.8.7:444//brokerapi/api/brokerapi/ProvideTransactions
