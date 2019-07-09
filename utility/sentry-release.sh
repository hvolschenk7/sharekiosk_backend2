#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.8.0",
    "refs": [{
        "repository":"pallidus-fintech/atrade_backend",
        "commit":"316ee27b356f0ba8ea01b2c9abb829f48f1bc0f4",
        "previousCommit":"0c66a2cec3c253400d5db4b3bda946fc5d40d35e"
    }],
    "projects":["atrade_backend"]
}
'
