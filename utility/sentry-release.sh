#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.8.1",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"30f177e190f4435b9085b55bfdc7702a6ee30ade",
        "previousCommit":"316ee27b356f0ba8ea01b2c9abb829f48f1bc0f4"
    }],
    "projects":["sharekiosk_backend"]
}
'
