#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.4.2",
    "refs": [{
        "repository":"pallidus-fintech/atrade_backend",
        "commit":"6014ab5c65dc094ac7606878557d2836fb30e00c",
        "previousCommit":"eb5f960382abfaaf79dcd518b83bb003d97021c1"
    }],
    "projects":["atrade_backend"]
}
'
