#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.12.1",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"32d4ad1c9978231213bd0f9adabf5da795a6b5e8",
        "previousCommit":"088d23ecdf49c461de5490f72c61383fd5de8a0d"
    }],
    "projects":["sharekiosk_backend"]
}
'
