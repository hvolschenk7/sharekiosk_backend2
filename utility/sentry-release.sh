#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.14.2",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"e2cfc2c07bbc0d7a7d1871cd23c3d9ca349d23e3",
        "previousCommit":"1339b9410692d1caebe8c36fa5a2c3bd9968de3b"
    }],
    "projects":["sharekiosk_backend"]
}
'
