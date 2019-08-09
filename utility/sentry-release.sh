#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.11.2",
    "refs": [{
        "repository":"pallidus-fintech/sharekiosk_backend",
        "commit":"8e42635becb01f61904a567f9bf9e0b578908bf1",
        "previousCommit":"cee5d75cf12988b60f76bbb62496cf86e44e6f45"
    }],
    "projects":["sharekiosk_backend"]
}
'
