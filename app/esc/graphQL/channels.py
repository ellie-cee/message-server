from .base import GraphQL


class Channels(GraphQL):
    def getPublicationByName(self,name):
        return next(filter(lambda x: name in x.get("name"),self.getPublications().search("data.publications.nodes",[])),None)
    def getPublications(self):
        return self.run(
            """
            query publications {
                publications(first: 10) {
                    nodes {
                        id
                        autoPublish
                        name
                        supportsFuturePublishing
                    }
                }
            }
            """
        )