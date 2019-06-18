#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.2.0",
    "refs": [{
        "repository":"pallidus-fintech/atrade_backend",
        "commit":"9f43aa485df73e61b0634624647c2d60d480f2c9",
        "previousCommit":"eeaf43fdf723143e1b04b861e0dbbaca5751957f"
    }],
    "projects":["atrade_backend"]
}
'
