#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v2.5.0",
    "refs": [{
        "repository":"a-trade-brokerage/sharekiosk_backend",
        "commit":"ccf89a1c2406014c99c3beea80e2b204c1705ba3",
        "previousCommit":"1bbdf11b3f2ea8ee1cd7d8d054cd0b2d98f1d903"
    }],
    "projects":["sharekiosk_backend"]
}
'
