from .base import *

class MetaObject(GraphQL):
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
        
    