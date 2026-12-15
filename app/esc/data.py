from decimal import Decimal
import json
from jmespath import search as jpath
import datetime
from dict_recursive_update import recursive_update
from pathlib import Path
import sys
from django.forms.models import model_to_dict
from django.db import models,connection


from bs4 import BeautifulSoup



class SearchableLoadException(Exception):
    pass

class Data:
    @staticmethod
    def jsonify(value):
        if isinstance(value,models.Model):
            value = model_to_dict(value)|{"id":value.id}
            

        if isinstance(value,dict):
            ret = {}
            for key,value in value.items():
                if isinstance(value,Decimal):
                    ret[key] = float(value)
                elif isinstance(value,datetime.datetime):
                    ret[key] = value.strftime("%Y-%m-%d %H:%M:%S")
                elif isinstance(value,datetime.date):
                    ret[key] = value.strftime("%Y-%m-%d")
                elif hasattr(value,'dict'):
                    if hasattr(value,"data"):
                        return value.data
                    else:
                        return value.dict()
                elif isinstance(value,bytes):
                    ret[key] = str(value)
                else:
                    ret[key] = Data.jsonify(value)
            return ret
        elif isinstance(value,list):
            return [Data.jsonify(x) for x in value]
        elif isinstance(value,Searchable):
            return value.data
        else:
            return value
    @staticmethod
    def formatPhone(phone):
        try:
            return phonenumbers.format_number(phonenumbers.parse(phone,'US'),phonenumbers.PhoneNumberFormat.E164)
        except phonenumbers.phonenumberutil.NumberParseException:
            print(f"well this number just wrecked everything: {phone}",file=sys.stderr)
        return ""
    @staticmethod
    def partition(allrows,chunksize=4):
        ret = []
        
        total = len(allrows)
        
        if (total<chunksize):
            return [allrows]
            
        chunks = int(len(allrows)/chunksize)+ 1 if total%chunksize>0 else int(len(allrows)/chunksize)
        
        for i in range(chunks):
            slicer = slice
            ret.append(allrows[:chunksize])
            
            allrows = allrows[chunksize:]
        return ret
    


        

class Searchable(object):
    def __init__(self,data):
        self.data = None
        if data is None:
            return None
        if isinstance(data,dict):
            data = Data.jsonify(data)
        self.data = data
    def dict(self):
        return self.data
    def dumps(self):
        return json.dumps(Data.jsonify(self.dict()))
    def valid(self):
        return self.data is not None
    def search(self,path,default=None):
        ret =  jpath(path,self.data)
        if ret is None:
            return default
        return ret
    def has(self,key):
        return hasattr(self,key)
    def get(self,key,default=None):
        if "." in key:
            return self.search(key,default)
        if self.data is None:
            return None
        return self.data.get(key,default)
        
    def valueOf(self,key):
        ret = self.get(key)
        if ret is dict and self.search(f"{key}.refName"):
            return self.search(f"{key}.refName")
        else:
            return ret
    def dump(self,printIt=True,handle=sys.stdout):
        if printIt:
            print(json.dumps(Data.jsonify(self.data),indent=1),file=handle)
        else:
            return self.data
    def null(self):
        return self.data is None
    def empty(self):
        if self.null():
            return True
        if len(self.data)<1:
            return True
        return False
    def set(self,key,value):
        
        paths = list(reversed(key.split(".")))
        if isinstance(value,Searchable):
            value = value.data
        elif isinstance(value,list):
            value = [Data.jsonify(x) for x in value]
        elif isinstance(value,dict):
            value = Data.jsonify(value)
        
        
        if len(paths)>1:
            object = value
            for k in paths:
                object = {k:object}
            
            
            self.data = recursive_update(self.data,object)
            
        else:
            if self.data is not None:
                self.data[key] = value

    def clear(self,path):
        paths = list(reversed(path.split(".")))
        if len(paths)>1:
            object = self.data
            for path in paths[0:-1]:
                if path in object:
                    object = object[path]
            finalKey = paths[-1]
            if isinstance(object,dict):
                if finalKey in object:
                    del object[finalKey]
        else:
            if self.data is not None:
                del self.data[path]
                
    def searchable(self,key,default=None) -> 'Searchable':
        return self.getAsSearchable(key,default)
    
    def getAsSearchable(self,key,default={}):
        val = self.search(key)
        if isinstance(val,list):
            return [Searchable(x) for x in val]
        if isinstance(val,dict):
            return Searchable(val)
        if val is None:
            return Searchable(None)
        return val
    
    def append(self,key,value):
        myValue = self.search(key,[])
        myValue.append(value)
        self.set(key,myValue)
        return
        if key not in self.data:
            self.data[key] = value
        elif type(self.data[key]) is not list:
            self.data[key] = [self.data[key],value]
        else:
            self.data[key].append(value)
    def concat(self,key,value=[]):
        myValue = self.search(key,[])
        myValue+=value
        self.set(key,myValue)
        return
    @staticmethod
    def fromList(list):
        return [Searchable(x) for x in list]
    def dumpField(self,path):
        ret = self.search(path)
        if ret is None:
            print("None")
        else:
            if isinstance(ret,dict) or isinstance(ret,list):
                print(json.dumps(ret,indent=1))
            else:
                print(ret)
    def __str__(self):
        return json.dumps(Data.jsonify(self.data),indent=1)
    @staticmethod
    def merge(self,data):
        self.data = self.data|data
    def load(file)->'Searchable':
        data = {}
        try:
            with open(file) as jsonFile:
                data = json.load(jsonFile)
                return Searchable(data)
        except:
            raise SearchableLoadException
    def gid(self,path=None):
        idValue = None
        if path is None:
            idValue = self.get("id","0")
        else:
            idValue = self.search(f"{path}.id","0")

        return int(idValue.split("/")[-1])
        


class Vars:
    def __init__(self):
        self.path = Path("./.project_vars.json")
        file = Path(self.path)
        if file.exists():
            with open(file) as jsonFile:
                self.data = Searchable(json.load(jsonFile))
        else:
            self.data = {}
            self.write(self.data)
        
    def write(self):
        with open(self.path,"w") as jsonFile:
            json.dump(self.data.dict(),jsonFile)
    def get(self,path,default=None):
        return self.data.search(path,default)
    
    @staticmethod
    def value(path,default=None):
        return Vars().get(path,default)
    @staticmethod
    def set(path,value):
        vars = Vars()
        vars.data.set(path,value)
        vars.write()

class Database:
    @staticmethod
    def startUpdates():
        with connection.cursor() as cursor:
            cursor.execute("START TRANSACTION;")
        pass

    @staticmethod
    def endUpdates():
        print("Committing updates...")
        with connection.cursor() as cursor:
            cursor.execute("COMMIT;")
        pass
