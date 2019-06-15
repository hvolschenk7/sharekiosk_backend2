#!/bin/bash

# Delete release.
curl https://sentry.io/api/0/organizations/salicar/releases/v0.4.1/ \
  -X DELETE \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json'
