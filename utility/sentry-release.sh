#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v2.4.0",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"1bbdf11b3f2ea8ee1cd7d8d054cd0b2d98f1d903",
        "previousCommit":"3cd68c63665bef3b241e5595780593bead183e72"
    }],
    "projects":["sharekiosk_backend"]
}
'
