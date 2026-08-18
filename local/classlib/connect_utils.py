import uuid, sys, os, json, requests, traceback;

sys.path.append( os.environ["ROOT"] );
sys.path.append( os.path.dirname(os.environ["ROOT"]) );

from classlib.connect_generic import ConnectGeneric;
from classlib.connect_http import ConnectHttp;
from classlib.connect_disk import ConnectDisk;
from classlib.connect_ftp import ConnectFtp;

class ConnectUtils():
    @staticmethod
    def fromjson(js):
        if js["type"] == "http":
            obj = ConnectHttp();
            if obj.fromjson(js):
                return obj;
        elif js["type"] == "disk":
            obj = ConnectDisk();
            if obj.fromjson(js):
                return obj;
        elif js["type"] == "ftp":
            obj = ConnectFtp();
            if obj.fromjson(js):
                return obj;
        elif js["type"] == "mega":
            try:
                from classlib.connect_mega import ConnectMega;
                obj = ConnectMega();
                if obj.fromjson(js):
                    return obj;
            except Exception as e:
                print("Módulo mega indisponível:", e);
        elif js["type"] == "dropbox":
            try:
                from classlib.connect_dropbox import ConnectDropbox;
                obj = ConnectDropbox();
                if obj.fromjson(js):
                    return obj;
            except Exception as e:
                print("Módulo dropbox indisponível:", e);
        return None;