import uuid, sys, os, json, requests, traceback, time;

sys.path.append( os.environ["ROOT"] );
sys.path.append( os.path.dirname(os.environ["ROOT"]) );

from ftplib import FTP
from classlib.connect_generic import ConnectGeneric;

class ConnectFtp(ConnectGeneric):
    def __init__(self):
        self.username = "";
        self.password = "";
        self.host = "";
        self.directory = "/htdocs/uploads/";
        self.ftp = None;

    def start(self):
        try:
            if self.ftp == None:
                self.ftp = FTP(self.host, user=self.username, passwd=self.password)  # connect to host, default port
            return True;
        except:
            traceback.print_exc();
            self.ftp = None;
        return False;

    def test(self):
        return True;

    def tojson(self):
        return {"id" : self.id, "type" : "ftp", "password" : self.password, "username" : self.username, "host" : self.host, "directory" : self.directory};

    def fromjson(self, js):
        self.id = js["id"];
        self.username = js["username"];
        self.password = js["password"];
        self.host = js["host"];
        if js.get("directory") != None:
            self.directory = js["directory"];
        return True;

    def download(self, file, part, volume):
        try:
            ftp = FTP(self.host, user=self.username, passwd=self.password)
            local_filename = volume + "/" + str(uuid.uuid4());
            ftp.cwd('/')
            with open(local_filename, 'wb') as fp:
                filename = self.directory + file.id + "/" + os.path.basename(part["path"]);
                ftp.retrbinary("RETR " + filename, fp.write);
                return local_filename;
        except:
            traceback.print_exc();
            raise;
        return None;

    def upload(self, file, path):
        try:
            if self.start():
                file_remote = self.directory + file.id + "/" + os.path.basename(path)
                if self.__criar_diretorio__( self.directory, file.id):
                    with open(path, "rb") as file:
                        self.ftp.storbinary("STOR " + file_remote, file);
                        return True;
        except:
            traceback.print_exc();
            raise;
        return False;

    def __criar_diretorio__(self,  directory_parent, directory_create ):
        try:
            filelist = []
            exite = False;
            self.ftp.cwd(directory_parent);
            self.ftp.retrlines('LIST',filelist.append)
            for f in filelist:
                if f.split()[-1] == directory_create and f.upper().startswith('D'):
                    exite = True
            if not exite:
                self.ftp.mkd( directory_create );
            return True;
        except:
            traceback.print_exc();
            print("erro ao criar diretorio");
        finally:
            self.ftp.cwd('/')
        return False;