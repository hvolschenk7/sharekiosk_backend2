#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v2.0.1",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"f56fd4ab3aca16fbc9d0ecf6618c48fdbdfd2f73",
        "previousCommit":"5dcd945320610357ac1c45baa91666e9ebcc2d52"
    }],
    "projects":["sharekiosk_backend"]
}
'
