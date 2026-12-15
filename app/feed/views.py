from django.shortcuts import render
from django.http import HttpRequest
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from django.http import JsonResponse
from esc.views import Views


# Create your views here.

def message(request:HttpRequest,channel="default"):

    payload = Views.getJsonPayload(request)
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f"chat_{channel}",
        {"type": "chat.message", "message": payload}
    )
    return JsonResponse({"status": "sent"})

def index(request:HttpRequest):
    return render(
        request,
        "index.html"
    )
