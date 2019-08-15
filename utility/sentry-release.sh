#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.11.3",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"b0b7a228cc47c7835dee87750f4ebb41fa8d5cdb",
        "previousCommit":"8e42635becb01f61904a567f9bf9e0b578908bf1"
    }],
    "projects":["sharekiosk_backend"]
}
'
