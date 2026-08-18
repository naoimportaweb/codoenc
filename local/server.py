#!/usr/bin/python3

import socket, traceback, sys, os, threading, inspect, json, argparse;
import importlib, shutil;

CURRENTDIR = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())));
sys.path.append( CURRENTDIR );
sys.path.append( os.path.dirname( CURRENTDIR ) + "/api" );

os.environ["ROOT"] = CURRENTDIR;

from socket_python_io import SocketPythonIO;
from volume import Volume;
from classlib.config import Config;
from classlib.db import Db;

parser = argparse.ArgumentParser(description="");
parser.add_argument("-s", "--size", required=False, help="");
parser.add_argument("-p", "--port", required=False, help="");
args, _ = parser.parse_known_args();

ALLOWED_METHODS = {
    "services.workspace": {
        "Workspace": [
            "workspaceremotebackup", "workspaceremotebackupclear", "storeconfig",
            "addserver", "removeserverbyid", "listworkspace", "removefile",
            "listfiles", "close", "createworkspace", "appendlocal",
            "openworkspace", "saveworkspace", "clearworkspace",
            "exportworkspace", "importworkspace",
        ],
    },
    "services.local": {
        "Local": ["list", "removefile", "exportlocal", "importlocal"],
    },
    "services.file": {
        "File": ["exists", "repath"],
    },
};

class AccessControl:
    @staticmethod
    def authorized(module, classname, method):
        class_map = ALLOWED_METHODS.get(module);
        if class_map == None:
            return False;
        methods = class_map.get(classname);
        if methods == None:
            return False;
        return method in methods;

class Server:
    def __init__(self, port, size):
        self.config = Config( CURRENTDIR + "/data/config.json" );
        if port == None:
            port = self.config.port;
        if size == None:
            size = self.config.size;
        self.port = int(port);
        self.size = int(size);
        self.token = getattr(self.config, "token", None);
        if self.token == None or str(self.token).strip() == "":
            raise Exception("Nenhum token configurado em local/data/config.json. Execute local/install.sh.");
        self.db = Db();
        self.volumes = [ self.createvolume() ];

    def __del__(self):
        self.db.closeall("workspace"); # fechar todos os workspaces....
        for volume in self.volumes:
            volume.close();

    def createvolume(self):
        v = Volume();
        v.create( self.size ); # X * 120GB
        if v.path == None:
            raise Exception("Não foi possível criar volume");
        return v;

    def process(self, connection, address):
        try:
            io = SocketPythonIO();
            receved = io.read(connection, address);
            data_js = json.loads( receved.decode("utf-8") );
            if not isinstance(data_js, dict):
                raise ValueError("Payload JSON inválido.");
            if data_js.get("token") != self.token:
                raise PermissionError("Token inválido.");
            module = data_js.get("module");
            classname = data_js.get("class");
            method = data_js.get("method");
            parameters = data_js.get("parameters");
            if not AccessControl.authorized(module, classname, method):
                raise PermissionError("Chamada de método não autorizada: " + str(module) + "/" + str(classname) + "/" + str(method));
            if not isinstance(parameters, dict):
                raise ValueError("Parâmetros devem ser um objeto JSON.");
            module_obj = importlib.import_module( module + "_service" )
            importlib.reload( module_obj );
            class_din = getattr(module_obj, classname + "Service")
            object_inst = class_din();
            method_ = getattr(object_inst, method);
            retorno =  { "status" : True, "return" :  method_(parameters, self.db, self.volumes[-1].path, connection, address) };
        except:
            traceback.print_exc();
            retorno = {"status" : False};
        try:
            connection.sendall( json.dumps(retorno).encode("utf-8") );
        except:
            traceback.print_exc();
        connection.close();

    def open(self):
        bind_ip = getattr(self.config, "ip_restriction", "127.0.0.1");
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as serversocket:
            serversocket.bind((bind_ip, self.port));
            serversocket.listen(10);
            while True:
                try:
                    connection, address = serversocket.accept();
                    threading.Thread(target=self.process, args=(connection, address)).start();
                except KeyboardInterrupt:
                    sys.exit(0);
                except:
                    traceback.print_exc();

if __name__ == "__main__":
    if os.geteuid() == 0:
        server = Server(args.port, args.size);
        server.open();
    else:
        print("Não é root, abortando.");