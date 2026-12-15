from django.http import HttpRequest

from shopify_sites.models import ShopifySite,ShopifyWebhookType,ShopifyWebhook,WebhookInstallException
from esc.graphQL.base import ShopifyTokenException,ShopifyTokenGrantException
from django.shortcuts import redirect,render
import jwt

class SiteNotFoundException(Exception):
    pass

class Installer:
    shopifySite:ShopifySite=None
    request:HttpRequest=None
    hassErrors:bool = False
    errors=[]


    def __init__(self,request:HttpRequest):
        self.request=request

    def installWebhooks(self):
        self.shopifySite.startSession()
        for webhookType in ShopifyWebhookType.objects.filter(default=True):
            webhook,created = ShopifyWebhook.objects.get_or_create(
                webhookType=webhookType
            )
            if created:
                webhook.webhookPath = webhookType.path
                webhook.webhookFilter = webhookType.filter
                webhook.shopifySite = self.shopifySite
                webhook.save()
            if not webhook.shopifyId:
                try:
                    webhook.install()
                except:
                    self.hassErrors=True

    def installEmbedded(self,request:HttpRequest,shopifySite:ShopifySite):
        self.shopifySite = shopifySite
        if shopifySite.installed:
            return
        if not shopifySite.accessToken:
             self.processTokenExchange(request,shopifySite)
        try:
            self.installWebhooks()
            shopifySite.installed = True
            shopifySite.save()
        except:
             render("installer/error.html")
        self.shopifySite.installed = True
        self.shopifySite.save()
        redirect("/shopify")
        
    def installClassicFlow(self,shopifySite:ShopifySite):
         self.shopifySite = shopifySite
    def processTokenExchange(self,request:HttpRequest,shopifySite:ShopifySite,retrying=False):

        shop = request.GET.get("shop")
        session = request.GET.get("id_token")
        if shop is None or session is None:
            fields = []
            if shop is None:
                fields.append("Shop Name")
            if session is None:
                fields.append("Session Token")
            missing_fields = "\n".join(f"<li>{x}</li>" for x in fields)
            return render(
                request,
                "tokens/error.html",
                {"error_message":f"Missing Parameters: <ul>{missing_fields}</ul>"}
            )

        try:
            result = jwt.decode(
                session,
                shopifySite.clientSecret(),
                audience=shopifySite.shopifyClientId,
                algorithms=["HS256"],
                leeway=60*60*24,
                options={"require": ["iss", "dest", "sub", "jti", "sid"]},
            )
            if result.get("aud")==shopifySite.shopifyClientId:
                print(f"Found token for {shopifySite.shopName} ({shopifySite.shopifyClientId})")
        except:
            raise ShopifyTokenGrantException
        if shopifySite.accessToken and not retrying:
            try:
                shopIsAuthorized = shopifySite.shopDetails()
                return
            except ShopifyTokenException:
                print("Stale Token, proceeding")
        credentials = ShopifySite.retrieveAccessToken(
            shop=shop,
            session=session,
            clientId=shopifySite.clientId(),
            clientSecret=shopifySite.clientSecret()
        )
        shopifySite.accessToken = credentials.get("access_token")
        shopifySite.save()
        shopifySite.shopDetails()
