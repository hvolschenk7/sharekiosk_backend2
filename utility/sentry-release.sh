#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.10.0",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"c7d069440c6062cebc2d069d97e26519c078679c",
        "previousCommit":"1bdc62ac00bdf96c0cfc06289e5fa492c33cd371"
    }],
    "projects":["sharekiosk_backend"]
}
'
