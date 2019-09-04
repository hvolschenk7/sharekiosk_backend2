#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.12.0",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"088d23ecdf49c461de5490f72c61383fd5de8a0d",
        "previousCommit":"b0b7a228cc47c7835dee87750f4ebb41fa8d5cdb"
    }],
    "projects":["sharekiosk_backend"]
}
'
