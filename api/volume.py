import os, uuid, getpass, inspect, sys, traceback, subprocess
import random
CURRENTDIR = os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe())));
sys.path.append( CURRENTDIR);

class Volume:
    def __init__(self):
        self.volume_name = None;
        self.path = None;

    def password(self, tamanho):
        return str(uuid.uuid4());

    def create(self, tamanhoGB, volume_name=None):
        if volume_name == None:
            volume_name = str(uuid.uuid4())[:8];
        self.volume_name = volume_name;
        senha = self.password(64);
        command = [ '/bin/bash', CURRENTDIR + '/bash/create_volume.sh', self.volume_name, str(tamanhoGB) ];
        p = subprocess.run(command, input=senha.encode("utf-8"), capture_output=True);
        if p.returncode == 0:
            self.path = "/tmp/" + self.volume_name;
            return self.path;
        else:
            traceback.print_exc();
            print(p.stderr.decode("utf-8", errors="replace"));
            return None;

    def close(self):
        command = [ '/bin/bash', CURRENTDIR + '/bash/close_volume.sh', self.path, self.volume_name ];
        p = subprocess.run(command, capture_output=True);
        if p.returncode == 0:
            try:
                os.unlink( "/tmp/" + self.volume_name + ".img" );
            except:
                traceback.print_exc();
        return True;

if __name__ == "__main__":
    tamanhoGB = 1;
    v = Volume();
    retorno = v.create( tamanhoGB );