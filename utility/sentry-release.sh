#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/a-trade/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v2.6.2",
    "refs": [{
        "repository":"a-trade-brokerage/sharekiosk_backend",
        "commit":"36461bc9fe4af4e4d25232a0de8719cbe095c56c",
        "previousCommit":"ccf89a1c2406014c99c3beea80e2b204c1705ba3"
    }],
    "projects":["sharekiosk_backend"]
}
'
