import os
import traceback
from typing import Iterable
from django.shortcuts import render,redirect
from django.template.loader import render_to_string
from django.http import HttpResponse,HttpRequest

import json
import logging
from django.conf import settings
from django.template import RequestContext
from django.core.mail import EmailMultiAlternatives

from django.views.decorators.csrf import csrf_exempt
from lm import settings

from django.http import FileResponse
import datetime
import random
logger = logging.Logger(__name__)
from .data import Data, Searchable
import pathlib
import logging
from django.core.paginator import Paginator


class Views:
    @staticmethod
    def jsonResponse(payload,status=200):
        payload["status"] = status
        return HttpResponse(
            json.dumps(Data.jsonify(payload)),
            content_type="application/json",
            status=status
        )
    @staticmethod
    def jsonError(e):
        return Views.jsonResponse(
            {
                "error":str(e),
                "status":500
            },
            status=500
        )
    @staticmethod
    def getJsonPayload(request:HttpRequest):
        return json.loads(request.body.decode("utf-8"))
    @staticmethod
    def searchableJson(request:HttpRequest):
        return Searchable(Views.getJsonPayload(request))
        
    @staticmethod
    def htmlResponse(content,status=200):
        return HttpResponse(
            content=content,
            content_type="text/html",
            status=status
        )
    @staticmethod
    def jsonStatus(message="Completed",status=200,detail=""):
        print(f"JSON STATUS: {message}")
        return HttpResponse(
            json.dumps(
                {
                    "message":message,
                    "status":status,
                    "detail":detail
                }
            ),
            content_type="application/json",
            status=status
        )

    @staticmethod
    def paginate(results:Iterable,perPage=25,page=1):    
        paginator = Paginator(
            results,
            per_page=perPage
        )
        return {
            "page":paginator.page(page if page else 1),
            "current_page":str(page),
            "pages":[str(x) for x in paginator.page_range],
            "perPage":perPage,
            "embedded":True,
        }