#!/usr/bin/env python

import requests

response = requests.post(
    "https://local.goatse.cx/message/ass-2-ass",
     headers={
        "Content-Type":"application/json"
    },
    json={
        "type":"dewqdewqdew",
        "type":"hey now",
        "dewqdewq":"dewdewqde"
    },
    verify=False
)

print(response.json())