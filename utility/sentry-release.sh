#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.16.0",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"e65e0846a85b4fe4d92fa25ed192b4922e6c85a6",
        "previousCommit":"8e78e1941df890d5b6dcfb06b3046af26288e704"
    }],
    "projects":["sharekiosk_backend"]
}
'
