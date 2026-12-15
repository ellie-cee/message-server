import math
import os
from typing import List
import urllib.error
import shopify
import json

from esc.data import Searchable
import sys
import logging
import urllib
import time
import signal
import http.client
import traceback
import functools
logger = logging.getLogger((__name__))


def log(message):
    print(message,flush=True)


class GraphQLRequestException(Exception):
    message="GraphQL Error"
    pass

class RetyrableGraphQLException(Exception):
    message=""
    def __init__(self,message):
        self.message = message
class UnretryableNetworkException(Exception):
    message:str=200
    def __init__(self,message:int=200):
        self.message = message
class UnretryableQueryException(GraphQLRequestException):
    pass

class MissingQueryException(UnretryableQueryException):
    pass
class ShopifyTokenGrantException(GraphQLRequestException):
    pass

class ThrottledException(GraphQLRequestException):
    pauseFor=0
    def __init__(self,queryCost,available):
        self.pauseFor = int((queryCost/available)*4)


class DuplicateHandlerError(UnretryableQueryException):
    pass

class ResourceNotFoundException(GraphQLRequestException):
    message=""
    def __init__(self,message):
        self.message = message

class GraphQlSyntaxError(UnretryableQueryException):
    message=""
    def __init__(self,message):
        self.message = message

class GqlDetailedException(GraphQLRequestException):
    detail = ""
    def __init__(self,detail):
        self.detail = detail
        
class QueryCostExceededException(GraphQLRequestException):
    maxCost = 1000
    cost = 9000
    overage = 0
    message = ""
    def __init__(self,max,cost):
        self.maxCost = max
        self.cost = cost
        self.overage = self.cost-self.maxCost
        self.message = f"Query exceeds max cost. Trim by {self.overage}"
class MalformedQueryError(GraphQLRequestException):
    message = None
    def __init__(self,error:dict):
        self.message = error.get('message')
class AccessScopeException(UnretryableQueryException):
    message=""
    def __init__(self,message=""):
        self.message = message

class InvalidURLException(UnretryableQueryException):
    message=""
    def __init__(self,message=""):
        self.message = message


class MetafieldValue:
    namespace:str=None
    key:str=None
    value=None
    type:str="single_line_text_field"
    def __init__(self,metafield:dict):
        if metafield is not None:
            self.namespace = metafield.get("namespace")
            self.key = metafield.get("key")
            self.type = metafield.get("type")
            if "json" in self.type:
                try:
                    self.value = json.loads(metafield.get("value"))
                except:
                    self.value = None
            else:
                self.value = metafield.get("value")
        self = None
    def dict(self):
        return {
            "namespace":self.namespace,
            "key":self.key,
            "value":self.value,
            "type":self.type,
        }
    
    
    




class GqlReturn(Searchable):
    errorDetails=None
    def errors(self,dump=False):
        if not hasattr(self,"errorDetails"):
            errorDetails = self.findErrors(self.data)
            setattr(self,"errorDetails",errorDetails)
            
               
        return self.errorDetails
    def userErrorMessages(self,object=None):
        return [x.get("message") for x in self.userErrors(object)]
    def userErrors(self,object=None):
        if object is None:
            object=self.data
        if isinstance(object, dict):
            if "userErrors" in object:
                return object["userErrors"]
            for key in object:
                if isinstance(object[key],dict):
                    item = self.userErrors(object[key])
                    if item is not None:
                        return item
        return None
    def extension(self,path=None):
        if path is not None:
            return self.search(f"extensions.{path}")
        return self.searchable("extensions")
    def cost(self,field=None):
        if field is not None:
            return self.extension(f"cost.{field}")
        return self.extension()
        
    def findErrors(self,object):
        if isinstance(object, dict):
            if "userErrors" in object:
                return object["userErrors"]
            elif "errors" in object:
                return [{"message":x.get("message"),"code":x.get("code"),"field":Searchable(x).search("problems[0].path[-1]")} for x in object.get("errors")]
            for key in object:
                item = self.findErrors(object[key])
                if item is not None:
                    return item
            
        elif isinstance(object, list):  
            for element in object:
                item = self.findErrors(element)
                if item is not None:
                    return item
        return None
    def errorMessages(self):
        if self.errors() is None:
            return []
        return [x.get("message") for x in self.errors()]
    def errorMessage(self):
        messages = self.errorMessages()
        if len(messages):
            return messages[0]
        else:
            return ""
        
    def errorCodes(self):
        if self.errors() is None:
            return []
        return [x.get("code") for x in self.errors()]
    def hasErrorCode(self,code):
        return code in self.errorCodes()
    def hasErrors(self):
        return self.errors() is not None and  len(self.errors())>0
    def nodes(self,path):
        return [GqlReturn(x) for x in self.search(f"{path}.nodes",[])]
    def throttleRemaining(self):
        return self.search("extensions.cost.throttleStatus.currentlyAvailable",0)
    def maxThrottle(self):
        return self.search("extensions.cost.throttleStatus.maximumAvailable",0)    
    
    def isDevThrottled(self):
        errors = self.findErrors(self.data)
        if errors is not None:
            for error in errors:
                if "Too many attempts" in error.get("message",error.get("code")):
                    self.dump()
                    return True
        return False
    def getDataRoot(self):
        actualData = None
        if self.data.get("data") is None:
            maxCostCondition = next(
                filter(
                    lambda x:x.get("code")=="MAX_COST_EXCEEDED"),
                    iter(self.data.get("errors",[])
                ),
                None
            )
            if maxCostCondition is not None:
                raise QueryCostExceededException(maxCostCondition.get("maxCost"),maxCostCondition.get("cost"))
            
            return self
        
        for key,value in self.data.get("data").items():
            if key not in ["errors","userErrors"]:
                actualData = value        
                break
        if actualData is not None:
            self.data = actualData
        return Searchable(self.data)
    def isUnauthorized(self):
        if "Unauthorized" in self.errorMessages():
            return True
        return False
    def gql(self,path,default=None):
        retVal = self.search(path)
        if isinstance(retVal,list):
            return [GqlReturn(x) for x in retVal]
        elif retVal is None:
            return default
        else:
            return GqlReturn(retVal)
    
    def collapse(self,object):
        pass
    def extractMetafields(self,initialPath="metafields") -> Searchable:
        returnValues = Searchable({})
        for metafield in self.nodes(initialPath):
            returnValues.set(
                metafield.get("key"),
                metafield.get("value")
            )
        return returnValues
    def metafieldsDict(self,initialPath="metafields") -> dict:
        return {f"{metafield.get("namespace")}.{metafield.get("key")}":metafield.get("value") for metafield in self.nodes(initialPath)}
    def metafieldValue(self,path):
        value = self.search(path)
        if value is not None:
            return MetafieldValue(value)
        return None
    def collapse(self):
        return GqlReturn.collapseQuery(self.data)
    
    @staticmethod
    def metafieldsTree(metafields:List[dict]):
        parsed = Searchable({})
        for metafield in metafields:
            value = metafield.get("value")
            if metafield.get("jsonValue") is not None:
                value = metafield.get("jsonValue")
            elif "json" in metafield.get("type"):
                
                value = json.loads(value)
            parsed.set(
                f"{metafield.get("namespace")}.{metafield.get("key")}",
                value
            )
        return parsed.dict()
    @staticmethod
    def collapseQuery(data):
        if isinstance(data,dict):
            ret = {}
            for key,value in data.items():
                if value is None:
                    ret[key]= None
                    continue
                if hasattr(value,'dict'):
                    value = value.dict()
                if key=="metafields":
                    #print(key,GqlReturn.metafieldsTree(value.get("nodes",[])))
                    ret[key] = GqlReturn.metafieldsTree(value.get("nodes",[]))
                elif isinstance(value,dict):
                    if value.get("nodes") is not None:
                        ret[key] = GqlReturn.collapseQuery(value.get("nodes"))
                    else:
                        ret[key] = GqlReturn.collapseQuery(value)
                elif isinstance(value,bytes):
                    ret[key] = str(value)
                else:
                    ret[key] = GqlReturn.collapseQuery(value)
            return ret
        elif isinstance(data,list):
            return [GqlReturn.collapseQuery(x) for x in data]
        elif isinstance(data,Searchable):
            return data.data
        else:
            return data
        







def log(message):
    logger.error(message)
    

def catchNetWorkError(fn):
    def wrapper(self, *args, **kwargs):
        retry = True
        retryCount = 0
        while retry and retryCount<10:
            try:
                
                ret:GqlReturn = fn(self,*args, **kwargs)
                if os.environ.get("SHOW_COST"):
                    print(f"query cost: {ret.cost("actualQueryCost")}")
                
                
                if ret.isDevThrottled():
                    retry = True
                    retryCount = retryCount + 1
                    print(f"dev throttle: retrying {retryCount}/10")
                    time.sleep(20)
                else:
                    retry = False
                    return ret
            except ResourceNotFoundException as e:
                raise e
            except UnretryableQueryException as e:
                raise e
            except QueryCostExceededException as e:
                raise e
            except MalformedQueryError as e:
                raise e
            except ThrottledException as e:
                time.sleep(e.pauseFor)
            
            except GqlDetailedException as e:
                raise e
            except UnretryableNetworkException as e:
                raise e
            except RetyrableGraphQLException as e:
                print(e.message)
                retryCount = retryCount + 1
                time.sleep(3)
            except urllib.error.HTTPError as e:
                if e.status==401:
                    return GqlReturn(
                        {
                            "data":{},
                            "errors":[
                                {
                                    "code":401,
                                    "message":"Unauthorized"
                                }
                            ]
                        }
                    )
                if e.status==504:
                    return GqlReturn(
                        {
                            "data":{},
                            "errors":[
                                {
                                    "code":504,
                                    "message":"Gateway Timeout"
                                }
                            ]
                        }
                    )
                retryCount = retryCount + 1
                time.sleep(3)
            except GraphQlSyntaxError as e:
                print(e.message)
                raise e
            except urllib.error.URLError as e:
                logger.error(e)
                retryCount = retryCount + 1
                log(f"retrying {retryCount}/10")
                time.sleep(3)
            except http.client.RemoteDisconnected:
                raise e
                logger.error(e)
                retryCount = retryCount + 1
                log(f"retrying {retryCount}/10")
                time.sleep(3)
            
            except KeyboardInterrupt:
                sys.exit()
            except SystemExit:
                sys.exit()
            
    
            except Exception as e:
                traceback.print_exc()
                logger.error(e.__class__)
                retryCount = retryCount + 1
                log(f"retrying {retryCount}/10")
                time.sleep(3)
    wrapper.__name__ = fn.__name__
    return wrapper
    
class GraphQL:
    isMutation:bool = False
    isCreate:bool = False
    def __init__(self,debug=False,searchable=True,minThrottle=1000):
        self.debugging = debug
        self.debuggingIndent=1
        self.searchable = searchable
        self.minThrottleAvailable=minThrottle
    def debug(self,value=True,level=1):
        self.debugging = value
        self.debuggingIndent = level

    
    def log(self,*message):
        if os.environ.get("DEBUG"):
            print(*message)
            
        
    @catchNetWorkError    
    def run(self,query,variables={},searchable=True,throttle=5000) -> GqlReturn:
        if query is None:
            raise MissingQueryException

        isMutation = "mutation" in query
        isCreate = "create" in query.lower()
        
        retVal = None
        ret = None
        try:
            
            jsonReturn = shopify.GraphQL().execute(query,variables)
            ret = json.loads(jsonReturn)
            
        except SystemExit:
            sys.exit()    
        except KeyboardInterrupt:
            sys.exit()
        except ConnectionResetError:
            if self.isMutation and self.isCreate:
                raise UnretryableNetworkException("Connection Reset By Peer")
            raise RetyrableGraphQLException("Connection Reset By Peer")
            
        
        except urllib.error.HTTPError as e:
            if e.status==401:
                raise AccessScopeException("Access Denied")
            if e.status==504:
                if self.isMutation and self.isCreate:
                    raise UnretryableNetworkException("Gateway Timeout")
                raise RetyrableGraphQLException("Gateway Timeout")
        except:
            traceback.print_exc()
            raise GqlDetailedException(traceback.format_exc())
            
            
            return GqlReturn(
                {
                    "data":{},
                    "errors":[
                        {
                            "code":401,
                            "message":"Unauthorized"
                        }
                    ]
                }
            )
        
        
        retVal:GqlReturn = GqlReturn(ret)
        if os.environ.get("DEBUG"):
            retVal.dump()
            
        extensions = retVal.searchable("extensions")
  

        

        if retVal.get("errors") is None:
            userErrors = retVal.userErrors()
            try:
                if userErrors is not None:
                    for error in userErrors:
                        match(error.get("code")):
                            case "DUPLICATED_OPTION_VALUE":
                                raise GraphQlSyntaxError(error.get("message"))
                            case "HANDLE_NOT_UNIQUE":
                                raise DuplicateHandlerError
                            case "HANDLE_NOT_UNIQUE":
                                raise DuplicateHandlerError
                            case "TAKEN":
                                raise DuplicateHandlerError
                            case "INVALID_VALUE":
                                raise ResourceNotFoundException(error.get("message"))
                            case "INVALID_IMAGE_SOURCE_URL":
                                raise InvalidURLException

            except RecursionError:
                pass
        for error in [Searchable(x) for x in retVal.get("errors",[])]:
                if os.environ.get("DEBUG"):
                    print(error)
                match error.search("extensions.code"):
                    case "variableNotDefined":
                        raise GraphQlSyntaxError(error.get("message"))
                    case "undefinedType":
                        raise GraphQlSyntaxError(error.get("message"))
                    case "missingRequiredArguments":
                        raise GraphQlSyntaxError(error.get("message"))
                    case "ACCESS_DENIED":
                        raise AccessScopeException(error.get("message"))
                    case "THROTTLED":
                        print(f" throttling {extensions.search("cost.requestedQueryCost")} {extensions.search("cost.currentlyAvailable")}")
                        print(json.dumps(retVal.get("errors"),indent=1))
                        extensions.dump()
                        try:
                            raise ThrottledException(
                                extensions.search("cost.requestedQueryCost"),
                                extensions.search("cost.currentlyAvailable")
                            )
                        except TypeError:
                            
                            raise ThrottledException(
                                extensions.search("cost.requestedQueryCost"),
                                extensions.search("cost.currentlyAvailable",1)
                            )
                        pass
                    case "MAX_COST_EXCEEDED":
                        
                        raise QueryCostExceededException(
                            error.search("extensions.maxCost"),
                            error.search("extensions.cost")
                        )
                    case "selectionMismatch":
                        raise GraphQlSyntaxError(error.get("message"))
                    case "undefinedField":
                        raise GraphQlSyntaxError(error.get("message"))
                    case "INVALID_VARIABLE":
                        raise GraphQlSyntaxError(error.get("message"))
                    case "INVALID_VALUE":
                        raise GraphQlSyntaxError(error.get("message"))
                    case "PARSE_ERROR":
                        raise MalformedQueryError(error)
        throttleStatus = extensions.search("cost.throttleStatus")
        percentageRemaining=100
        if throttleStatus:
            try:
                percentageRemaining = math.floor((throttleStatus.get("currentlyAvailable",1)/throttleStatus.get("maximumAvailable",0))*100)
            except AttributeError:
                traceback.print_exc()
            
            

        
            
        #print(f" throttle status {throttleStatus.get("currentlyAvailable")} {throttleStatus.get("maximumAvailable")}",flush=True)
        if percentageRemaining<=25:
            print(f" throttling {throttleStatus.get("currentlyAvailable")} {throttleStatus.get("maximumAvailable")}",flush=True)
            raise ThrottledException(100,100)
        
        return retVal
    
    def all(self,query,params):
        print("all")
        
        return functools.reduce(
            lambda a,b:a+[GqlReturn(x) for x in b],
            self.iterable(query,params)
        )
    def queryFor(type,query=None):
        return None
        


class GraphQlIterator(GraphQL):
    query:str
    params:dict
    pageInfoRoot:str=""
    def __init__(self,query,params={},pageInfoRoot=None):
        super().__init__(searchable=True,debug=False)
        self.endCursor = None
        self.hasNextPage = True
        self.query = query
        self.params = params
        self.records = []
        self.pageInfoRoot = pageInfoRoot
        self.currentRecordIndex = 0

    def runQuery(self):
        response = self.run(
            self.query,
            self.params|{"after":self.endCursor}
        )

      
      
        if response.get("data") is not None:
            try:
                dataRoot = f'data.{next(iter(response.search("data").keys()),None)}'
                if self.pageInfoRoot is not None:
                    dataRoot = f"{dataRoot}.{self.pageInfoRoot}"
                self.records = [GqlReturn(x) for x in response.search(f"{dataRoot}.nodes",[])]        
                self.currentRecordIndex = 0

                self.hasNextPage = response.search(f"{dataRoot}.pageInfo.hasNextPage",False)
                self.endCursor = response.search(f"{dataRoot}.pageInfo.endCursor")
                self.currentRecordIndex = 0
            except:
                traceback.print_exc()
                sys.exit()
    def __iter__(self):
        return self
    def __next__(self) -> GqlReturn:
        if self.currentRecordIndex>=len(self.records) or len(self.records)<1:
            if not self.hasNextPage:
                raise StopIteration
            self.runQuery()

        if len(self.records)<1:
            raise StopIteration
        try:
            record = self.records[self.currentRecordIndex]
            self.currentRecordIndex+=1
            return record
        except:
            traceback.print_exc()
            raise StopIteration
        
