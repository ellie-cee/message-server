from pathlib import Path

from django.template import Template, Context
from weasyprint import HTML

from portal_app import settings

class Renderer:
    @staticmethod
    def render(template:str,context:dict={}):
        template = Template(template)
        templateContext = Context(context)
        return template.render(templateContext)
    
        
        
        