#!/bin/bash

# Create (POST) / update (PUT) a new release
curl https://sentry.io/api/0/organizations/pallidus/releases/ \
  -X POST \
  -H 'Authorization: Bearer b81b0fb6a86a4eaaa49105cda4390e908b3b558059044a79b3ac3467558b7a0e' \
  -H 'Content-Type: application/json' \
  -d '
  {
    "version": "v1.6.1",
    "refs": [{
        "repository":"pallidus-fintech/atrade_backend",
        "commit":"9444ba50b142262480035a7d1e4f66fa3cb201c4",
        "previousCommit":"c57465b01b09d0cfe3a8dbe1d8b553975381e717"
    }],
    "projects":["atrade_backend"]
}
'
