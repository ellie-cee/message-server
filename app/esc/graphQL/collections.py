from .base import *
from .channels import Channels

class Collections(GraphQL):
    
    def create(self,input):
        return self.run(
            """
            mutation CollectionCreate($collection: CollectionCreateInput!) {
                collectionCreate(collection: $collection) {
                    collection {
                        id
                        title
                        sources {
                            __typename
                            id
                            title
                        }
                    }
                    userErrors {
                        field
                        message
                    }
                }
            }
            """,
            input
        )
    def delete(self,collectionId) -> GqlReturn:
        result = GraphQL().run(
            """
            mutation collectionDelete($input: CollectionDeleteInput!) {
                collectionDelete(input: $input) {
                    id: deletedCollectionId
                    shop {
                        id
                        name
                    }
                    userErrors {
                        field
                        message
                    }
                }
            }
            """,
            {
                "input":{
                    "id":collectionId
                }
            }

        )
        return result.gql("data.collectionDelete")

    def publishToOnlineStore(self,collectionId):
        channel = Channels().getPublicationByName("Online Store")
        return self.publishCollection(collectionId,channel.get("id"))
    def publishCollection(self,collectionId,channelId):
        print(collectionId,channelId)
        #channelId = "gid://shopify/Publication/138350493936"
        return self.run(
            """
            mutation collectionPublish($input: CollectionPublishInput!) {
                collectionPublish(input: $input) {
                    collection {
                        id
                    }
        
                    userErrors {
                    field
                        message
                    }
                }
            }
            """,
            {
                "input":{
                    "collectionPublications":{
                        "publicationId":channelId
                    },
                    "id":collectionId,
                }
                
            }
        )
    def collectionByHandle(self,handle):

        candidates = self.run(
            """
            query getCollections($query:String) {
                collections(first:2,query:$query) {
                    nodes {
                        id
                        handle
                    }
                }
            }
            """,
            {
                "query":f'handle:"{handle}"'
            }
        )
        return next(
            filter(lambda x:x.get("handle")==handle,candidates.nodes("data.collections")),
            None
        )