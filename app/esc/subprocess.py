import os
import subprocess
import traceback
from portal_app import settings
from portal.models import ProcessRunner
import signal
from pathlib import Path

class AlreadyRunningException(Exception):
    pass
class Subprocess:
    
    args:list=[]
    command:str = "echo.py"
    def __init__(self,command:str="echo.py",*args):
        self.command=command
        self.args = [
            os.environ.get("PIPENV_PATH"),"run",
            os.path.join(settings.BASE_DIR,"scripts",command)
        ]+list(args)
    def run(self,check=True):
        processRunner,created = ProcessRunner.objects.get_or_create(command=self.command)
        if not created:
            if processRunner.running() and check:
                return processRunner
                
        with open(os.path.join(settings.LOG_DIR,"subprocess.log"),"a") as logFile:
            process = subprocess.Popen(
                self.args,
                start_new_session=True,
                stdout=logFile,
                stderr=logFile,
                stdin=subprocess.DEVNULL
            )
            processRunner.pid = process.pid
            processRunner.save()

        return processRunner

def process_runner(fn):
    def wrapper(*args, **kwargs):
        pid = os.getpid()
        processRunner,created = ProcessRunner.objects.get_or_create(pid=pid)
        print("process_runner")
        try:
            result =  fn(*args, **kwargs)
        except SystemExit:
            pass
        except:
            traceback.print_exc();
        print("finished")
        processRunner.delete()
    wrapper.__name__ = fn.__name__
    return wrapper