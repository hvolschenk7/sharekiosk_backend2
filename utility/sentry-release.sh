#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.11.1",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"cee5d75cf12988b60f76bbb62496cf86e44e6f45",
        "previousCommit":"5f8273f7dc8a6ba670c2ad2dcb71857cd96e7cf9"
    }],
    "projects":["sharekiosk_backend"]
}
'
