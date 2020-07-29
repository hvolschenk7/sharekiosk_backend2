#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v2.2.0",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"0c9ef0bbb39a649b04b77ff869280c2dd088e12f",
        "previousCommit":"7c9c53457708921ae44d42e0c2ff762e1c8e9915"
    }],
    "projects":["sharekiosk_backend"]
}
'
