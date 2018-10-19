#!/bin/bash

supervisorctl stop apscheduler
supervisorctl stop dramatiq
supervisorctl stop atrade_backend

supervisorctl start atrade_backend
supervisorctl start dramatiq
supervisorctl start apscheduler

