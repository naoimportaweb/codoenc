import socket, json, os, sys, inspect;

class LocalConnect:
    def __init__(self, ip="127.0.0.1", port=50000):
        self.ip = ip;
        self.port = int(port);
        self.connect = None;
        self.token = self.__load_token__();

    def __load_token__(self):
        candidates = [];
        if os.environ.get("ROOT") != None:
            candidates.append( os.path.join(os.environ["ROOT"], "local", "data", "config.json") );
        candidates.append( "/opt/codoencrypt/local/data/config.json" );
        candidates.append( os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(inspect.getfile(inspect.currentframe()))))), "local", "data", "config.json") );
        for path in candidates:
            try:
                if os.path.exists(path):
                    js = json.load(open(path, "r"));
                    if js.get("token"):
                        return str(js["token"]);
            except:
                pass;
        return "";

    def open(self):
        self.connect = socket.socket(socket.AF_INET, socket.SOCK_STREAM);
        self.connect.settimeout(30);
        self.connect.connect(( self.ip , self.port ));

    def send(self, module, classname, method, data_js):
        payload = {"module" : module, "class" : classname, "method" : method, "parameters" : data_js, "token" : self.token};
        self.connect.send( json.dumps(payload).encode("utf-8") );
        data = ""
        while True:
            buffer = self.connect.recv(1024);
            if not buffer:
                break
            data = data + buffer.decode("utf-8");
        return json.loads(data) ;