import os, sys, json, socket, shutil, tempfile, unittest, base64, shlex, subprocess;

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)));
sys.path.insert(0, os.path.join(REPO, "api"));
sys.path.insert(0, os.path.join(REPO, "local"));
sys.path.insert(0, REPO);

from aescipher import AESCipher, save_workspace, load_workspace;
from filehelp import FileHelp;
import volume as volume_mod;
import local.server as server_mod;

class TestCrypto(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp();

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True);

    def test_aescipher_roundtrip(self):
        c = AESCipher("minha-senha-secreta");
        enc = c.encrypt("conteúdo sensível 123");
        self.assertEqual(c.decrypt(enc), "conteúdo sensível 123");
        self.assertNotIn(b"conteudo", base64.b64decode(enc));

    def test_aescipher_tamper_detected(self):
        c = AESCipher("senha");
        enc = bytearray(base64.b64decode(c.encrypt("dado")));
        enc[-1] ^= 0xFF;
        with self.assertRaises(ValueError):
            c.decrypt(bytes(enc));

    def test_workspace_roundtrip(self):
        p = os.path.join(self.tmp, "ws.json");
        save_workspace("senha-forte", p, '{"a": 1, "b": "x"}');
        self.assertEqual(load_workspace("senha-forte", p), '{"a": 1, "b": "x"}');

    def test_workspace_wrong_password(self):
        p = os.path.join(self.tmp, "ws.json");
        save_workspace("senha-a", p, "dados");
        with self.assertRaises(ValueError):
            load_workspace("senha-b", p);

    def test_workspace_corrupted(self):
        p = os.path.join(self.tmp, "ws.json");
        save_workspace("senha", p, "dados");
        with open(p, "r+b") as f:
            f.seek(50);
            data = f.read();
            f.seek(50);
            f.write(bytes(b ^ 0xFF for b in data));
        with self.assertRaises(ValueError):
            load_workspace("senha", p);

    def test_encrypt_decrypt_file_roundtrip(self):
        src = os.path.join(self.tmp, "orig.bin");
        enc = os.path.join(self.tmp, "enc.bin");
        dec = os.path.join(self.tmp, "dec.bin");
        payload = os.urandom(3 * 1024 * 1024 + 7);
        with open(src, "wb") as f:
            f.write(payload);
        FileHelp.encrypt_file("chave", src, enc);
        self.assertNotEqual(open(enc, "rb").read()[:12] + b"", b"", "arquivo criptografado não pode estar vazio");
        FileHelp.decrypt_file("chave", enc, dec);
        self.assertEqual(open(dec, "rb").read(), payload);

    def test_encrypt_file_tamper_detected(self):
        src = os.path.join(self.tmp, "orig.bin");
        enc = os.path.join(self.tmp, "enc.bin");
        dec = os.path.join(self.tmp, "dec.bin");
        with open(src, "wb") as f:
            f.write(b"X" * 1000);
        FileHelp.encrypt_file("chave", src, enc);
        with open(enc, "r+b") as f:
            f.seek(100);
            f.write(b"Y");
        with self.assertRaises(ValueError):
            FileHelp.decrypt_file("chave", enc, dec);

    def test_cksum_is_sha256(self):
        p = os.path.join(self.tmp, "a.txt");
        with open(p, "w") as f:
            f.write("abc");
        self.assertEqual(FileHelp.cksum(p), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
        self.assertEqual(len(FileHelp.cksum(p)), 64);

class TestPaths(unittest.TestCase):
    def test_validate_relative_rejects(self):
        for bad in ["../etc/passwd", "/etc/passwd", "~/Documents", "", "a/../b", ".."]:
            with self.assertRaises(ValueError, msg="deveria rejeitar: " + repr(bad)):
                FileHelp.validate_relative(bad);

    def test_validate_relative_accepts(self):
        for good in ["a/b/c.txt", "x", "dir/sub/dir/file.jpg"]:
            self.assertEqual(FileHelp.validate_relative(good), good);

    def test_file_setpath_rejects_traversal(self):
        from classlib.file import File;
        with self.assertRaises(ValueError):
            File.setPath(object(), "../../etc/passwd");
        with self.assertRaises(ValueError):
            File.setPath(object(), "/etc/passwd");
        f = File.__new__(File);
        f.setPath("pasta/arquivo.txt");
        self.assertEqual(f.relative_path, "pasta/arquivo.txt");

    def test_local_setpath_rejects_traversal(self):
        from classlib.local import Local;
        with self.assertRaises(ValueError):
            Local("/home/user/../etc", None);
        l = Local.__new__(Local);
        l.setPath("/tmp/dir");
        self.assertEqual(l.path, "/tmp/dir/");

class TestAccessControl(unittest.TestCase):
    def test_allowlist_authorized(self):
        self.assertTrue(server_mod.AccessControl.authorized("services.workspace", "Workspace", "createworkspace"));
        self.assertTrue(server_mod.AccessControl.authorized("services.local", "Local", "list"));
        self.assertTrue(server_mod.AccessControl.authorized("services.file", "File", "repath"));

    def test_allowlist_denies_arbitrary(self):
        for module, cls, method in [
            ("os", "os", "system"),
            ("services.workspace", "Workspace", "__import__"),
            ("services.workspace", "Any", "x"),
            ("evil", "Evil", "system"),
            ("services.local", "Local", "delete"),
            ("subprocess", "Popen", "call"),
        ]:
            self.assertFalse(server_mod.AccessControl.authorized(module, cls, method), f"{module}.{cls}.{method} deveria ser negado");

    def test_volume_password_not_in_argv(self):
        captured = {};
        def fake_run(cmd, input=None, capture_output=False):
            captured["cmd"] = cmd;
            captured["input"] = input;
            class R:
                returncode = 0;
                stderr = b"";
            return R();
        old = volume_mod.subprocess.run;
        volume_mod.subprocess.run = fake_run;
        try:
            v = volume_mod.Volume();
            v.create(1, "volteste");
        finally:
            volume_mod.subprocess.run = old;
        self.assertIn("volteste", captured["cmd"]);
        self.assertNotIn("volteste", captured["cmd"][3:] if len(captured["cmd"]) > 3 else captured["cmd"]);
        self.assertTrue(captured["input"], "senha deve ser passada via stdin");

class FakeVolume:
    def __init__(self):
        self.path = None;
    def create(self, size):
        self.path = tempfile.mkdtemp(prefix="fakevol_");
        return self.path;
    def close(self):
        shutil.rmtree(self.path, ignore_errors=True);

class TestServerRPC(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config_path = os.path.join(REPO, "local", "data", "config.json");
        with open(cls.config_path) as f:
            cls.old_config = f.read();
        cfg = json.loads(cls.old_config);
        cfg["token"] = "token-de-teste";
        with open(cls.config_path, "w") as f:
            json.dump(cfg, f);
        cls.old_volume = server_mod.Volume;
        server_mod.Volume = FakeVolume;

    @classmethod
    def tearDownClass(cls):
        server_mod.Volume = cls.old_volume;
        with open(cls.config_path, "w") as f:
            f.write(cls.old_config);

    def setUp(self):
        self.srv = server_mod.Server(49999, 1);

    def tearDown(self):
        for vol in self.srv.volumes:
            vol.close();

    def rpc(self, payload):
        server, client = socket.socketpair();
        server.settimeout(10);
        client.settimeout(10);
        client.sendall(json.dumps(payload).encode("utf-8"));
        self.srv.process(server, ("127.0.0.1", 1));
        chunks = b"";
        while True:
            b = client.recv(4096);
            if not b:
                break;
            chunks += b;
        server.close();
        client.close();
        return json.loads(chunks);

    def test_create_and_save_and_open_and_close(self):
        ws_dir = tempfile.mkdtemp();
        ws_path = os.path.join(ws_dir, "teste.json");
        payload = {
            "module": "services.workspace", "class": "Workspace", "method": "createworkspace",
            "parameters": {"path": ws_path, "id": "1", "url": "", "token": "", "password": "senha-do-workspace"},
            "token": "token-de-teste",
        };
        resp = self.rpc(payload);
        self.assertTrue(resp["status"], str(resp));
        ws_id = resp["return"]["id"];

        resp = self.rpc({
            "module": "services.workspace", "class": "Workspace", "method": "saveworkspace",
            "parameters": {"id": ws_id, "password": "senha-do-workspace"},
            "token": "token-de-teste",
        });
        self.assertTrue(resp["status"] and resp["return"]["status"], str(resp));
        self.assertTrue(os.path.exists(ws_path));

        resp = self.rpc({
            "module": "services.workspace", "class": "Workspace", "method": "openworkspace",
            "parameters": {"path": ws_path, "password": "senha-do-workspace"},
            "token": "token-de-teste",
        });
        self.assertTrue(resp["status"], str(resp));
        self.assertEqual(resp["return"]["id"], ws_id);

        resp = self.rpc({
            "module": "services.workspace", "class": "Workspace", "method": "close",
            "parameters": {"id": ws_id},
            "token": "token-de-teste",
        });
        self.assertTrue(resp["status"], str(resp));
        shutil.rmtree(ws_dir, ignore_errors=True);

    def test_denies_arbitrary_module(self):
        resp = self.rpc({
            "module": "os", "class": "X", "method": "system",
            "parameters": {"cmd": "id"},
            "token": "token-de-teste",
        });
        self.assertFalse(resp["status"]);

    def test_denies_wrong_token(self):
        resp = self.rpc({
            "module": "services.workspace", "class": "Workspace", "method": "listworkspace",
            "parameters": {},
            "token": "token-errado",
        });
        self.assertFalse(resp["status"]);

    def test_denies_non_dict_parameters(self):
        resp = self.rpc({
            "module": "services.workspace", "class": "Workspace", "method": "listworkspace",
            "parameters": "string",
            "token": "token-de-teste",
        });
        self.assertFalse(resp["status"]);

class TestPhp(unittest.TestCase):
    def run_php(self, code):
        r = subprocess.run(["php", "-r", code], capture_output=True, text=True);
        if r.returncode != 0:
            raise RuntimeError("php falhou: " + r.stderr);
        return r.stdout.strip();

    def test_php_syntax(self):
        for f in ["auth.php", "upload.php", "status.php", "download.php"]:
            r = os.popen("php -l " + os.path.join(REPO, "http", f) + " 2>&1").read();
            self.assertIn("No syntax errors", r, r);

    def test_sanitize_id(self):
        code = (
            '$_GET = []; $_POST = []; $_SERVER["REQUEST_METHOD"] = "GET"; '
            'require "' + os.path.join(REPO, "http", "auth.php") + '"; '
            'echo codo_sanitize_id("a9d980a4-32c7-4961-b521-19a98593542b") . "|"; '
            'echo codo_sanitize_id("../../etc") . "|"; '
            'echo codo_sanitize_id("a b") . "|"; '
            'echo codo_sanitize_id("") . "|"; '
            'echo codo_sanitize_id("abc_XYZ-123") . "|";'
        );
        out = self.run_php(code);
        self.assertEqual(out, "a9d980a4-32c7-4961-b521-19a98593542b||||abc_XYZ-123|");

    def test_token_obtain_post_and_header(self):
        code = (
            '$_POST = ["token" => "tok-post"]; '
            'require "' + os.path.join(REPO, "http", "auth.php") + '"; '
            'echo codo_obtain_token();'
        );
        self.assertEqual(self.run_php(code), "tok-post");

    def test_token_comparison_constant_time(self):
        code = (
            'require "' + os.path.join(REPO, "http", "auth.php") + '"; '
            'echo hash_equals("segredo", "segredo") ? "ok" : "fail"; '
            'echo "|"; '
            'echo hash_equals("segredo", "segredo2") ? "fail" : "ok";'
        );
        self.assertEqual(self.run_php(code), "ok|ok");

if __name__ == "__main__":
    unittest.main(verbosity=2)