from django.urls import path
from .consumers import MessageConsumer

websocket_urlpatterns = [
    path("ws/feed/<str:channel>",MessageConsumer.as_asgi())
]
