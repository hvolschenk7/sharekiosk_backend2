#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.6.3",
    "refs": [{
        "repository":"pallidus-fintech/atrade_backend",
        "commit":"61ccaac57c9204400a270f34ceb6ba669a5cc13c",
        "previousCommit":"8a610c371da6a14d69081fb71022d377952791bb"
    }],
    "projects":["atrade_backend"]
}
'
