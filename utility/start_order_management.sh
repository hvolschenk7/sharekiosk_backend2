#!/bin/bash

CURRENT_DIR=$(pwd)

filename="order_router.sid"

file="$CURRENT_DIR/$filename"

[ -f $file ] && rm $file

supervisorctl start order_management
