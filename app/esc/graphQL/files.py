import json
import os
import pathlib
import sys
import time
from typing import Dict, List

import magic
import requests

from .base import GqlReturn, GraphQL, UnretryableQueryException
from esc.data import Data, Searchable


class FileTooLargeException(UnretryableQueryException):
    message:str=""
    codes:str=""
    details:str
    def __init__(self,errorsNode:list):
        self.message = errorsNode.get("messages")
        self.code =  errorsNode.get("code")
        self.details = errorsNode.get("details")
        
class FileDetails(object):
    url = None
    id = None
    alt = None
    filename = None
    status=None
    errors:list = []
    def __init__(self,node:GqlReturn):
        if node is not None:
            self.url = node.search("preview.image.url")
            if node.get("filename") is not None:
                self.filename = node.get("filename")
            elif self.url is not None:
                self.filename = self.url.split("?")[0].split("/")[-1]
            self.id = node.get("id")
            self.alt = node.get("alt") if node.get("alt") else self.filename
            self.status = node.get("fileStatus")
            self.errors = [x.get("message") for x in node.get("fileErrors",[])]
            
        
    def dict(self):
        return {
            "url":self.url,
            "id":self.id,
            "filename":self.filename,
            "alt":self.alt,
            "status":self.status
        }
    def searchable(self):
        return Searchable(self.dict())
    def __str__(self):
        return json.dumps(self.dict(),indent=1)
    
class FileUploadException(Exception):
    message:str = None
    def __init__(self,fileDetails:FileDetails):
        self.message = "; ".join(fileDetails.errors)

class Files(GraphQL):
    def __init__(self, debug=False, gql=True, minThrottle=1000):
        super().__init__(debug, gql, minThrottle)
    def getFileDetail(self,imageId) -> FileDetails:
        filesList = GraphQL().run(
            """
            query getDBFIles($query:String) {
                files(first:10,query:$query) {
                    nodes {
                        id
                        alt
                        preview {
                            image {
                                url
                            }
                        }
                        fileStatus
                        fileErrors {
                            message
                        }
                    }
                }
            }
            """,
            {
                "query":f"id:{imageId.split("/")[-1]}"
            }
        )
        for file in filesList.nodes("data.files"):
            if file.get("id")==imageId:
               return FileDetails(file)
        return None
    def getFileDetails(self,filename,alt=None) -> FileDetails:
        filesList = GraphQL().run(
            """
            query getDBFIles($query:String) {
                files(first:10,query:$query) {
                    nodes {
                        id
                        alt
                        preview {
                            image {
                                url
                            }
                        }
                        fileStatus
                        fileErrors {
                            message
                        }
                    }
                }
            }
            """,
            {
                "query":f"filename:{filename}"
            }
        )
        
        for file in filesList.nodes("data.files"):    
            if self.nodeMatches(file,filename,alt):
                return FileDetails(file)
    
    def nodeMatches(self,file:GqlReturn,filename,alt):
        fileName = file.search("preview.image.url","").split("?")[0].split("/")[-1]
        
        if fileName==filename or ".".join(filename.split(".")[0:-1])==".".join(fileName.split(".")[0:-1]):
            return True
        elif file.get("alt")==alt:
            return True

    def createOne(self,url:str,filename=None,type="IMAGE",wait=False,altText=None,replace=False,**args) -> FileDetails:
        
        if filename is None:
            filename = url.split("?")[0].split("/")[-1]
        if altText is None:
            altText=filename

        
        fileDetails = self.getFileDetails(filename,alt=altText)

        if fileDetails:
            print(f"file details")
            Searchable(fileDetails.dict()).dump()
        
        if fileDetails and not replace:
            print(fileDetails.dict())
            if fileDetails.id is not None:
                return fileDetails
        
        if altText is None:
            altText = filename

        
        
        
        payload = {
            "originalSource":url,
            "filename":filename,
            "contentType":type,
            "alt":altText,
        }
        if type!="FILE":
            payload["duplicateResolutionMode"]="REPLACE"
        ret:GqlReturn = None
        if fileDetails and replace:
            ret = GraphQL().run(
            """
                mutation fileUpdate($files: [FileUpdateInput!]!) {
                    fileUpdate(files: $files) {
                        files {
                           id
                            alt
                            fileStatus
                            fileErrors {
                                message
                                code
                                details
                            }
                            preview {
                                image {
                                    url
                                }
                            }
                        }
                        userErrors {
                            field
                            message
                            code
                        }
                    }
                }
                """,
                {
                    "files":[
                        {
                            "originalSource":url,
                            "filename":filename,
                            "alt":altText,
                            "id":fileDetails.id
                        }
                    ]
                }
            ).gql("data.fileUpdate")
        else:
            ret =  GraphQL().run(
                """
                mutation fileCreate($files: [FileCreateInput!]!) {
                    fileCreate(files: $files) {
                        files {
                            id
                            alt
                            fileStatus
                            fileErrors {
                                message
                                code
                                details
                            }
                            preview {
                                image {
                                    url
                                }
                            }
                        }
                        userErrors {
                            field
                            message
                            code
                        }
                    }
                }
                """,
                {
                    "files":[
                        payload
                    ]
                }
            ).gql("data.fileCreate")
        ret.dump()

        for fileNode in ret.get("files",[]):
            for error in fileNode.get("fileErrors",[]):
                raise FileTooLargeException(error)




        fileNode:GqlReturn
        fileDetails:FileDetails
        path = "data.fileCreate.files"
        if replace and fileDetails and fileDetails.id:
            "data.fileUpdate.files"

        for fileNode in ret.gql("files"):
            if self.nodeMatches(fileNode,filename,altText):
                fileDetails = FileDetails(fileNode)

        if not wait or fileDetails.id is None:
            return FileDetails(fileNode)
        
        
        attemptsCount = 0
        cutoff = 10
        updatedDetails:FileDetails = None
        while attemptsCount<cutoff:
            
            updatedDetails = self.getFileDetail(fileDetails.id)
            print(f"status: {updatedDetails.status}")
            if updatedDetails.status=="FAILED":
                raise FileUploadException(fileDetails)
            if updatedDetails.status=="READY":
                return updatedDetails
            attemptsCount+=1
            print(f"waiting {attemptsCount}/{cutoff}")
            time.sleep(1)    
        return updatedDetails
    
    def create(self,files) -> Dict[str,FileDetails]:

        fileOperation = GraphQL().run(
                """
                mutation fileCreate($files: [FileCreateInput!]!) {
                    fileCreate(files: $files) {
                        files {
                            id
                            alt
                            fileStatus
                            preview {
                                image {
                                    url
                                }
                            }
                        }
                        userErrors {
                            field
                            message
                            code
                        }
                    }
                }
                """,
                {
                    "files":files
                }
            )
        
        return {
            image.filename:image for image in 
            map(
                lambda node:FileDetails(node),
                fileOperation.gql("data.fileCreate.files",[])
            )
        }
    def update(self,files):
        fileOperation = GraphQL().run(
                """
                mutation fileUpdate($files: [FileUpdateInput!]!) {
                    fileUpdate(files: $files) {
                        files {
                            id
                            preview {
                                image {
                                    url
                                }
                            }
                            alt
                            fileStatus
                        }
                        userErrors {
                            field
                            message
                            code
                        }
                    }
                }
                """,
                {
                    "files":files
                }
            )
        return {
            image.filename:image for image in 
            map(
                lambda node:FileDetails(node),
                fileOperation.gql("data.fileUpdate.files",[])
            )
        }
    def uploadJpeg(self,url,filename,type="IMAGE",wait=False,altText=None,**args) -> FileDetails:
        fixedFilename = filename.replace("jpeg","jpg")
        outputFile = pathlib.Path(f"tmp/{fixedFilename}")
        with open(outputFile,"wb") as output:
            response = requests.get(url)
            output.write(response.content)
        return self.upload(outputFile,update=False,altText=altText,**args)
    def upload(self,file:pathlib.Path,update=False,altText=None) -> FileDetails:
        filename = file.name
        fileDetails:FileDetails = self.getFileDetails(filename)

        if fileDetails.id is not None and not update:
            return fileDetails
        if altText is None:
            altText = filename
        stageUpload = GraphQL().run(
            """
            mutation stagedUploadsCreate($input: [StagedUploadInput!]!) {
                stagedUploadsCreate(input: $input) {
                    stagedTargets {
                        url
                        resourceUrl
                        parameters {
                            name
                            value
                        }
                    }
                    userErrors {
                        field
                        message
                    }
                }
            }
            """,
            {
                "input":[
                    {
                        "filename":filename,
                        "mimeType":magic.from_file(file),
                        "resource":"FILE",
                        "httpMethod":"PUT"
                    },
                ]
            }
        )
        stagedUpload = stageUpload.getAsSearchable("data.stagedUploadsCreate.stagedTargets[0]")
        stagedUploadUrl = stagedUpload.get("resourceUrl")
        headers = {x.get("name"):x.get("value") for x in stagedUpload.get("parameters")}
        
        response = requests.put(
            stagedUpload.get("url"),
            data=open(file,"rb"),
            headers=headers
        )
        
        fileOperation = None
        fileId = None
        if fileId is None:
            
            fileOperation = GraphQL().run(
                """
                mutation fileCreate($files: [FileCreateInput!]!) {
                    fileCreate(files: $files) {
                        files {
                            id
                            fileStatus
                            alt
                            createdAt
                        }
                        userErrors {
                            field
                            message
                        }
                    }
                }
                """,
                {
                    "files":[
                        {
                            "alt":altText,
                            "contentType":"IMAGE" if "image" in magic.from_file(file) else "FILE",
                            "originalSource":stagedUploadUrl

                        }
                    ]
                }
            )
            fileOperation.dump()
            return FileDetails(fileOperation.gql("data.fileCreate.files[0]"))
        else:
            
            fileOperation = GraphQL().run(
                    """
                    mutation fileUpdate($files: [FileUpdateInput!]!) {
                        fileUpdate(files: $files) {
                            files {
                                id
                                alt
                                fileStatus
                            }
                            userErrors {
                                field
                                message
                                code
                            }
                        }
                    }
                    """,
                    {
                        "files":[
                            {
                                "id":fileId,
                                "originalSource":stagedUploadUrl

                            }
                        ]
                    }
                )
            return FileDetails(fileOperation.gql("data.fileCreate.files[0]"))

        return imageId

class MetaField(GraphQL):
    maxFields = 25
    def upset(self,payload):
        
        if len(payload)>self.maxFields:
            chunks = Data.partition(payload,chunksize=25)
            for index,chunk in enumerate(chunks):
                self.log(f"Pushing {index+1}/{len(chunks)}")
                try:
                    ret = self.pushFields(chunk)
                except:
                    Searchable({"meta":chunk}).dump()
                    sys.exit()
                if os.environ.get("DEBUG"):
                    ret.dump()
        else:
            if os.environ.get("DEBUG"):
                self.pushFields(payload).dump()
    def clear(self,payload:List[dict]):
        if len(payload)>self.maxFields:
            for chunk in Data.partition(payload,chunksize=25):
                ret = self.clearFields(chunk)
                ret.dump()
        else:
            self.clearFields(payload).dump()
        
    def clearFields(self,metafields) -> GqlReturn:
        return self.run(
            """
            mutation MetafieldsDelete($metafields: [MetafieldIdentifierInput!]!) {
                metafieldsDelete(metafields: $metafields) {
                    deletedMetafields {
                        key
                        namespace
                        ownerId
                    }
                    userErrors {
                        field
                        message
                    }
                }
            }
            """,
            {"metafields":metafields}
        )
        
    def delete(self,metafieldId) -> GqlReturn:
        return self.run(
            """
            mutation metafieldDelete($input: MetafieldDeleteInput!) {
                metafieldDelete(input: $input) {
                    deletedId
                    userErrors {
                        field
                        message
                    }
                }
            }
            """,
            {
                "input":{
                    "id":metafieldId
                }
            }
        )
    def pushFields(self,payload) -> GqlReturn:
        result =  self.run(
            """
            mutation MetafieldsSet($metafields: [MetafieldsSetInput!]!) {
                metafieldsSet(metafields: $metafields) {
                    metafields {
                        key
                        namespace
                        value
                        createdAt
                        updatedAt
                    }
                    userErrors {
                        field
                        message
                        code
                    }
                }
            }""",
            {"metafields":payload}
        )
        
        return result