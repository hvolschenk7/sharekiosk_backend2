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
        "repository":"pallidus-fintech/atrade-backend",
        "commit":"8c5ccf1312161c8c2ca9bde01f9ff88107c1cbc8",
        "previousCommit":"df9bb3f8db3556d3507219c9c41997953541797b"
    }],
    "projects":["atrade-portal"]
}
'
