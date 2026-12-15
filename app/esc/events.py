

import functools

from django.http import HttpRequest


class ShopifyEvents:
    resourceId=None
    topic=None
    handle=None
    action="update"
    domain="none.myshopify.com"
    hmac = None
    eventId = None

    def __init__(self,request:HttpRequest):
        self.resourceId = request.headers.get("Shopify-Resource-Id")
        self.topic = request.headers.get("Shopify-Topic")
        self.handle = request.headers.get("Shopify-Handle")
        self.action = request.headers.get("Shopify-Action")
        self.domain = request.headers.get("Shopify-Shop-Domain")
        self.hmac = request.headers.get("Shopify-Hmac-Sha256")
        self.eventId = request.headers.get("Shopify-Event-Id")
    def dict(self):
        return functools.reduce(
            lambda a,b:a|{b:getattr(self,b)},
            ["resourceId","topic","handle","action","domain","hmac","eventId"],
            {}
        )
        

