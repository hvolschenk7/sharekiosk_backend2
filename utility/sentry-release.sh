#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.11.0",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"5f8273f7dc8a6ba670c2ad2dcb71857cd96e7cf9",
        "previousCommit":"c7d069440c6062cebc2d069d97e26519c078679c"
    }],
    "projects":["sharekiosk_backend"]
}
'
