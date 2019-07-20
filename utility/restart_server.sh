#!/bin/bash

supervisorctl stop sharekiosk_backend
supervisorctl stop order_management
supervisorctl stop market_data
supervisorctl stop apscheduler
supervisorctl stop dramatiq

supervisorctl start dramatiq
supervisorctl start apscheduler
supervisorctl start market_data
supervisorctl start order_management
supervisorctl start sharekiosk_backend
