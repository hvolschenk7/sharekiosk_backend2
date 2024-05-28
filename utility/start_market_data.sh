#!/bin/bash

CURRENT_DIR=$(pwd)

filename="market_data.sid"

file="$CURRENT_DIR/$filename"

[ -f $file ] && rm $file

supervisorctl start market_data
