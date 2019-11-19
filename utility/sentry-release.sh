#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.13.1",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"72ca5c3cff2462c2eae47f36d73daf43c606464a",
        "previousCommit":"c51467948455861e1b72032cdc8db342948f6a6c"
    }],
    "projects":["sharekiosk_backend"]
}
'
