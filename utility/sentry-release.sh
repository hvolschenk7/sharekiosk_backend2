#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.4.1",
    "refs": [{
        "repository":"pallidus-fintech/atrade_backend",
        "commit":"eb5f960382abfaaf79dcd518b83bb003d97021c1",
        "previousCommit":"525233132f78f0b4d681c66e892d1b6d4fd08261"
    }],
    "projects":["atrade_backend"]
}
'
