#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v2.1.0",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"7c9c53457708921ae44d42e0c2ff762e1c8e9915",
        "previousCommit":"f56fd4ab3aca16fbc9d0ecf6618c48fdbdfd2f73"
    }],
    "projects":["sharekiosk_backend"]
}
'
