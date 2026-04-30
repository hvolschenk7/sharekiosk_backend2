#!/bin/bash

SUPERVISORCTL=$(command -v supervisorctl)

if [ -z "$SUPERVISORCTL" ]; then
    echo "supervisorctl not found in PATH"
    exit 1
fi

sudo "$SUPERVISORCTL" stop order_management
