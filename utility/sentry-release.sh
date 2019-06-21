#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.5.0",
    "refs": [{
        "repository":"pallidus-fintech/atrade_backend",
        "commit":"ba1ee014c31b43541df40224dc9256e97e8bb102",
        "previousCommit":"6014ab5c65dc094ac7606878557d2836fb30e00c"
    }],
    "projects":["atrade_backend"]
}
'
