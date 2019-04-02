#!/bin/bash

supervisorctl stop atrade_backend
supervisorctl stop order_management
supervisorctl stop market_data
supervisorctl stop apscheduler
supervisorctl stop dramatiq

supervisorctl start dramatiq
supervisorctl start apscheduler
supervisorctl start market_data
supervisorctl start order_management
supervisorctl start atrade_backend
