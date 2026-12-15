
import json
import os

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from .media import Html
import logging
logger = logging.Logger(__name__)

class Email:
    @staticmethod
    def send(
        to="cassadyeleanor@gmail.com",
        source=f'"YWM Astro" <{os.environ.get("DEFAULT_EMAIL")}>',
        replyTo=None,
        subject="No Subject",
        body=None,
        template=None,
        context={},
        subType=None,
        bcc=None,
        snippet=None
    ):
        if body is None:
            body = render_to_string(
                template,
                context
            )
        args = {
            "subject":subject,
            "body":Html.htmlToText(body),
            "from_email":source,
            "to":[to],
        }

        if replyTo is not None:
            args["reply_to"] = [replyTo]
        if bcc is not None:
            args["bcc"] = bcc
        logger.error(args)
        msg = EmailMultiAlternatives(**args)
        msg.attach_alternative(
            body,
            "text/html"
        )
        msg.attach_alternative(
            body,
            "text/plain"
        )
        if subType is not None:
            msg.content_subtype="plain"
        
        msg.send()