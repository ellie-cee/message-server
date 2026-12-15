from typing import List

from .base import *
from esc.data import Data

class Metafield(GraphQL):
    maxFields = 25
    def upset(self,payload):
        
        if len(payload)>self.maxFields:
            chunks = Data.partition(payload,chunksize=25)
            for index,chunk in enumerate(chunks):
                self.log(f"Pushing {index+1}/{len(chunks)}")
                try:
                    ret = self.pushFields(chunk)
                except:
                    traceback.print_exc()
                    Searchable({"meta":chunk}).dump()
                    sys.exit()
                if os.environ.get("DEBUG"):
                    ret.dump()
        else:
            if os.environ.get("DEBUG") or True:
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
from .base import *

class Metaobject(GraphQL):
    def publish(self,id):
        return self.run(
            """
            mutation UpdateMetaobject($id: ID!, $metaobject: MetaobjectUpdateInput!) {
                metaobjectUpdate(id: $id, metaobject: $metaobject) {
                    metaobject {
                        handle
                        id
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
                "id":id,
                "metaobject":{
                    "capabilities":{
                        "publishable":{
                            "status":"ACTIVE"
                        }
                    }
                }
            }
        )
    def upsertV1(self,payload):
        result =  self.run(
            """
            mutation CreateMetaobject($handle: MetaobjectHandleInput!,$metaobject:MetaobjectUpsertInput!) {
                metaobjectUpsert(handle: $handle,metaobject:$metaobject) {
                    metaobject {
                       id
                        handle
                        type
                        definition {
                            id
                        }
                        displayName
                        type
                        fields {
                            key
                            value
                        }
                    }
                }
            }
            """,
            payload
        )
        resultMetaobject = result.gql("data.metaobjectUpsert.metaobject")
        return resultMetaobject
    
    def upsert(self,handle,type,fields):
        result =  self.run(
            """
            mutation CreateMetaobject($handle: MetaobjectHandleInput!,$metaobject:MetaobjectUpsertInput!) {
                metaobjectUpsert(handle: $handle,metaobject:$metaobject) {
                    metaobject {
                       id
                        handle
                        type
                        definition {
                            id
                        }
                        displayName
                        type
                        fields {
                            definition {
                                key
                                name
                                type {
                                    name
                                }
                            }
                            key
                            value
                            jsonValue
                            references(first:50) {
                                nodes {
                                    ... on Article {
                                        type: __typename
                                        id
                                        handle
                                        title
                                    }
                                    ... on Collection {
                                        type: __typename
                                        id
                                        handle
                                        title

                                    }
                                    ... on Company {
                                        type: __typename
                                        id
                                        title: name
                                    }
                                    ... on Customer {
                                        type: __typename
                                        id
                                        title: displayName
                                    }
                                    ... on GenericFile {
                                        type: __typename
                                        id
                                        title: alt
                                        url
                                    }
                                    ... on MediaImage {
                                        type: __typename
                                        id
                                        title: alt
                                        image {
                                            url
                                        }
                                    }
                                    ... on MediaImage {
                                        type: __typename
                                        id
                                        title: alt
                                        image {
                                            url
                                        }
                                        contentType: mediaContentType
                                    }
                                    ... on Metaobject {
                                        type: __typename
                                        handle
                                        id
                                        metaobjectType: type
                                        title: displayName
                                    }
                                    ... on Order {
                                        type:__typename
                                        id
                                        title: name
                                    }
                                    ... on Product {
                                        type: __typename
                                        id
                                        handle
                                        title
                                    }
                                    ... on ProductVariant {
                                        type: __typename
                                        id
                                        handle: sku
                                        title: displayName
                                        product {
                                            id
                                        }
                                    }
                                    ... on Video {
                                        type: __typename
                                        title: alt
                                        handle: filename
                                        id
                                    }
                                }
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
                "handle":{
                    "type":type,
                    "handle":handle,
                },
                "metaobject":{
                    "capabilities":{
                        "publishable": {
                            "status":"ACTIVE"
                        },
                    },
                    "fields":fields
                }
                
            }
        )
        resultMetaobject = result.gql("data.metaobjectUpsert.metaobject")
        
        if resultMetaobject is not None:
            return resultMetaobject
        else:
            result.dump()
            sys.exit()
            
    def create(self,input):
        return self.run(
            """
            mutation CreateMetaobject($metaobject: MetaobjectCreateInput!) {
                metaobjectCreate(metaobject: $metaobject) {
                    metaobject {
                       handle
                       id
                    }
                    userErrors {
                        field
                        message
                        code
                    }
                }
            }
            """,
            input
        )
    def getAllByType(self,objectType):
        return self.iterable(
            """
            query getMetaobjectsByType($type:String!,$after"String) {
                metaobjects(type:$type,first:100,after:$after) {
                    nodes {
                        handle
                        id
                        capabilities {
                            publishable {
                                status
                            }
                        }   
                    }
                    pageInfo {
                        hasNextPage
                        endCursor
                    }
                }
            }
            """,
            {"type":objectType}
        )
        
    def getByType(self,objectType):
        return self.run(
            """
            query getMetaobjectsByType($type:String!) {
                metaobjects(type:$type,first:100) {
                    nodes {
                        handle
                        id
                        name: field(key:"name") {
                            value
                        }
                    }
                }
            }
            """,
            {"type":objectType}
        )
    def swatches(self):
        return self.run(
            """
            query getSwatchMetaobjects   {
                metaobjects(type:"variant_swatch",first:100) {
                    nodes {
                        
                        handle
                        id
                        name: field(key:"name") {
                            value
                        }
                        color: field(key:"color") {
                            value
                        }
                        image: field(key:"swatch_image") {
                            
                            image: reference {
                                ... on MediaImage {
                                   id
                                   image {
                                       url
                                   }
                                }
                            }
                        }
                    }
                }
            }
            """,
            {}
        )
    def delete(self,id):
        return self.run(
            """
            mutation DeleteMetaobject($id: ID!) {
                metaobjectDelete(id: $id) {
                    deletedId
                    userErrors {
                        field
                        message
                        code
                    }
                }
            }
            """,
            {"id":id} 
        ).search("data.metaobjectDelete.deletedId")
    def update(self,id,fields):
        
            return self.run(
                """
                mutation UpdateMetaobject($id: ID!, $metaobject: MetaobjectUpdateInput!) {
                    metaobjectUpdate(id: $id, metaobject: $metaobject) {
                        metaobject {
                            id
                            handle
                            fields {
                                key
                                value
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
                    "id":id,
                    "metaobject":{
                        "fields":fields
                    }
                } 
            ).gql("data.metaobjectUpdate.metaobject")
        
    
        

    