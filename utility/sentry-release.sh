#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.1.0",
    "refs": [{
        "repository":"pallidus-fintech/atrade_backend",
        "commit":"eeaf43fdf723143e1b04b861e0dbbaca5751957f",
        "previousCommit":"f666b4850f9e89c1111b14a14a6f14fd59f62801"
    }],
    "projects":["atrade_backend"]
}
'
