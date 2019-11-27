#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.14.1",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"1339b9410692d1caebe8c36fa5a2c3bd9968de3b",
        "previousCommit":"9418a190b6f79f6da11410c4a651067f6489e62d"
    }],
    "projects":["sharekiosk_backend"]
}
'
