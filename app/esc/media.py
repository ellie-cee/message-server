from typing import Dict

from bs4 import BeautifulSoup

from .data import Searchable
from .graphQL.base import GqlReturn,InvalidURLException
from .graphQL.files import FileDetails, Files
from urllib.parse import urlsplit,SplitResult
from django.db.models import Q

from django.template import Template, Context
import requests


class Html(object):
    @staticmethod
    def extractLinks(html,tag):
        soup = BeautifulSoup(html, "html.parser")
        return [
            {"url":tag.attrs.get("href"),"label":tag.string}
            for tag in soup.find_all(tag)
        ]
    @staticmethod
    def extractLinkUrls(html,tag):
        return [x.get("url") for x in Html.extractLinks(html,tag)]
    @staticmethod
    def extractSources(html,tagName):
        if html is None:
            return []
        soup = BeautifulSoup(html, "html.parser")
        return [
            tag.attrs.get("src") for tag in soup.find_all(tagName)
        ]
    @staticmethod
    def extractHtmlImages(html,tagName):
        return [
            tag.split("?")[0].split("/")[-1] for tag in Html.extractSources(html,tagName)
        ]
    @staticmethod
    def htmlToRichtext(html,stripTextNodes=True,wrap=False,**args):
        
        soup = BeautifulSoup(html.replace("<br><br>","<br>"), "html.parser")
        for tag in soup.find_all("span","meta"):
            tag.unwrap()
        root:Dict[str,str|list] = {"type": "root", "children": []}
        
        for element in soup.children:
            if element.name not in ["p","ul"]:
                
                if hasattr(element,"children"):
                    childLength = len(list(element.children))            
                    for child in element.children:
                        print(element.name,"1")
                        parsed = Html.parseHtml(soup,child)
                        if isinstance(parsed,list):
                            root["children"]+=parsed
                        else:
                            root["children"].append(parsed)
                else:
                    
                    root["children"].append({"type": "text", "value": element.get_text()})
            else:
                
                parsed_element = Html.parseHtml(soup,element)

                

                if parsed_element:
                    while isinstance(parsed_element,list):
                        parsed_element = parsed_element[0]
                    if parsed_element:
                        if parsed_element.get("type")=="text":
                            root["children"].append(
                                {
                                    "type":"paragraph",
                                    "children":[parsed_element],
                                }
                            )
                        else:
                            root["children"].append(parsed_element)

        root["children"] = [child for child in filter(lambda x:not isinstance(x,list) and x is not None,root.get("children"))]
        if wrap:
            root["children"] = [{
                "type":"paragraph",
                "children":root["children"]
            }]
        if stripTextNodes:
            root["children"] = [child for child in filter(lambda x:x.get("type")!="text",root.get("children"))]
        
        
        return root
    
    @staticmethod
    def htmlToText(html):
        soup = BeautifulSoup(html,'html.parser')
        return soup.get_text()
    @staticmethod
    def extractList(html):
        soup = BeautifulSoup(html,'html.parser')
        return [y for y in filter(lambda z:z is not None,[x.string for x in soup.find_all("li")])]

    @staticmethod
    def innerHtml(soup,tag="span"):
        
        
        html = f"<{tag}></{tag}>"
        if soup is not None:
            html = f"<{tag}>{" ".join(str(x) for x in soup.children)}</{tag}>"
        
        return html
    @staticmethod
    def parseHtml(soup,element):
            if element.name in ["h1", "h2", "h3", "h4", "h5", "h6"]:
                return {
                    "type": "heading",
                    "children": [{"type": "text", "value": element.get_text(strip=True)}],
                    "level": int(element.name[1])
                }
            elif element.name == "br":
                return {
                    "type": "text",
                    "value":"\n"
                }
            elif element.name == "p":
                children = []
                postpend = []
                setBr = False
                for child in element.children:
                    if child.name is None:
                        children.append(
                            {
                                "type": "text",
                                "value": child
                            }
                        )
                    elif child.name=="br":
                        children.append({
                                "type": "text",
                                "value": "\n"
                            })
                    elif child.name == "strong":        
                        children.append({"type": "text", "value": child.get_text(strip=True), "bold": True})
                    elif child.name == "em":        
                        children.append({"type": "text", "value": child.get_text(strip=True), "italic": True})
                    else:
                        res = Html.parseHtml(soup,child)
                        if isinstance(res,list):
                            children+=res
                        else:
                            children.append(res)
                return {
                    "type":"paragraph",
                    "children":children,
                }
                
                if child.name == "em":
                    children.append({"type": "text", "value": child.get_text(strip=True), "italic": True})

                elif child.name == "br":
                    children.append({"type": "text", "value":"\n"})
                elif child.name == "span":
                    if hasattr(child,'children'):
                        for child in child.children:
                            if child.name=="br":
                                children.append({"type": "text", "value":"\n"})
                            else:
                                children.append({"type": "text", "value": child.get_text(strip=True)})        
                    else:
                        children.append({"type": "text", "value": child.get_text(strip=True)})
                elif child.name == "strong":
                    children.append({"type": "text", "value": child.get_text(strip=True), "bold": True})
                elif child.name == "a":
                    if child.has_attr("target"):
                        if child.has_attr("title"):
                            children.append({"type": "link", "url": child["href"], "target": child["target"], "title": child["title"], "children": [{"type": "text", "value": child.get_text(strip=True)}]})
                        else:
                            children.append({"type": "link", "url": child["href"], "children": [{"type": "text", "value": child.get_text(strip=True)}]})
                    else:
                        if child.has_attr("title"):
                            children.append({"type": "link", "url": child["href"], "title": child["title"], "children": [{"type": "text", "value": child.get_text(strip=True)}]})
                        else:
                            children.append({"type": "link", "url": child["href"], "children": [{"type": "text", "value": child.get_text(strip=True)}]})
                elif child.name is None:
                        children.append({
                            "type": "text",
                            "value": child
                        })
                else:
                    return {"type": "paragraph", "children": children}
        
            elif element.name in ["ul", "ol"]:
                list_type = "unordered" if element.name == "ul" else "ordered"
                children = []
                for li in element.find_all("li", recursive=False):
                    children.append(Html.parseHtml(soup,li))
                return {"listType": list_type, "type": "list", "children": children}
            
            elif element.name == "li":
                children = []
                for child in element.children:
                    if child.name == "i":
                        children.append({"type": "text", "value": child.get_text(strip=True), "italic": True})
                    elif child.name == "strong":
                        children.append({"type": "text", "value": child.get_text(strip=True), "bold": True})
                    elif child.name is None:
                        textValue = child.strip()
                        if len(textValue):
                            children.append({"type": "text", "value": child.strip()})
                return {"type": "list-item", "children": children}
            elif element.name == "em":
                return {"type": "text", "value": element.get_text(strip=True), "italic": True}

            elif element.name == "br":
                return {"type": "text", "value":"\n"}
            elif element.name == "span":
                children = []
                if hasattr(element,'children'):
                    for child in element.children:
                        if child.name=="br":
                            children.append({"type": "text", "value":"\n"})
                        elif child.name == "strong":
                            
                            children.append({"type": "text", "value": child.get_text(strip=True), "bold": True})
                        else:
                            children.append({"type": "text", "value": child.get_text(strip=True)})        
                    return children
                else:
                    return {"type": "text", "value": element.get_text(strip=True)}
                return children
            elif element.name == "strong":
                return {"type": "text", "value": element.get_text(strip=True), "bold": True}
            elif element.name == "em":
                return {"type": "text", "value": element.get_text(strip=True), "italic": True}
            elif element.name == "a":
                if element.has_attr("target"):
                    if element.has_attr("title"):
                        return {"type": "link", "url": element["href"], "target": element["target"], "title": element["title"], "elementren": [{"type": "text", "value": element.get_text(strip=True)}]}
                    else:
                        return {"type": "link", "url": element["href"], "children": [{"type": "text", "value": element.get_text(strip=True)}]}
                else:
                    record = {"type": "link", "children": [{"type": "text", "value": element.get_text(strip=True)}]}
                    if element.has_attr("title"):
                        record["title"] = element["title"]
                    if element.has_attr("href"):
                        record["url"] = element["href"]
                    return record
                        
            elif element.name is None:
                    return {
                        "type": "text",
                        "value": element
                    }
            else:
                children = []
                if hasattr(element,"children"):
                    for child in element.children:
                        if child.name is None:
                            text = str(child)
                            if len(text):
                                children.append({"type": "text", "value": " "})
                        else:
                            childElement = Html.parseHtml(soup,child)
                            if childElement is not None:
                                children.append(childElement)            
                else:
                    text = str(element)
                    if text!="None":
                        children.append({"type": "text", "value": " "})
                        
                if len(children):
                    return children
            
            return None
    @staticmethod
    def replaceAttributes(html,tagName,attribute,replacements:dict,removeInvalid=False):
        soup = BeautifulSoup(html,'html.parser')
        for tag in soup.find_all(tagName):
            source = tag.attrs.get(attribute)
            if source is not None:
                sourceFilename = source.split("?")[0].split("/")[-1]
                replacementValue = replacements.get(sourceFilename)
                
                if replacementValue is not None:
                    tag[attribute] = replacementValue
                else:
                    tag.decompose()
        return soup.prettify()
    
    
    
class Templates:
    @staticmethod
    def render(template:str,context:dict={}):
        template = Template(template)
        templateContext = Context(context)
        return template.render(templateContext)



