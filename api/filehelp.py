import os, random, struct, re, sys, subprocess, traceback, getpass;
import hashlib, pwd
from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes

class FileHelp:

    @staticmethod
    def home_dir():
        user = os.environ.get("SUDO_USER") or os.environ.get("USER") or getpass.getuser();
        try:
            return pwd.getpwnam(user).pw_dir;
        except KeyError:
            return os.path.expanduser("~");

    @staticmethod
    def home_user():
        return os.environ.get("SUDO_USER") or os.environ.get("USER") or getpass.getuser();

    @staticmethod
    def cksum(path):
        if os.path.exists( path ):
            with open( path, "rb") as f:
                file_hash = hashlib.sha256()
                while chunk := f.read(8192):
                    file_hash.update(chunk)
                return file_hash.hexdigest();
        return "";

    @staticmethod
    def uniformpath(path):
        path = path.replace("//", "/");
        if path == "~":
            path = FileHelp.home_dir();
        elif path.startswith("~/"):
            path = os.path.join(FileHelp.home_dir(), path[2:]);
        return os.path.normpath(path);

    @staticmethod
    def comparepath(path1, path2):
        path1 = FileHelp.uniformpath(path1);
        path2 = FileHelp.uniformpath(path2);
        return path1 == path2;

    @staticmethod
    def subtractpath(path_folder, path_file):
        path_folder = FileHelp.uniformpath(path_folder);
        path_file = FileHelp.uniformpath(path_file);
        return path_file[len(path_folder):];

    @staticmethod
    def validate_relative(path):
        if path is None or path.strip() == "":
            raise ValueError("Caminho relativo vazio.");
        path = path.replace("\\", "/");
        if path.startswith("/") or path.startswith("~"):
            raise ValueError("Caminho deve ser relativo: " + path);
        for part in path.split("/"):
            if part in ("..", "."):
                raise ValueError("Caminho inválido (.. ou .): " + path);
        return path;

    @staticmethod
    def splitfile(filename, tmp_dir, chunksize=1048576):
        if not tmp_dir.endswith("/"):
            tmp_dir = tmp_dir + "/";
        i = 0;
        sequencia = [];
        with open(filename, "rb") as f:
            while True:
                chunk = f.read(chunksize)
                if chunk:
                    part_path =  tmp_dir + str(i);
                    i = i + 1;
                    sequencia.append( part_path );
                    with open( part_path, "wb" ) as b:
                        b.write( chunk );
                else:
                    break
        return sequencia;

    @staticmethod
    def joinfile(files, output_file):
        with open(output_file, "wb") as b:
            for file in files:
                with open(file, 'rb') as f:
                    b.write(f.read())

    @staticmethod
    def encrypt_file(key, in_filename, out_filename, chunksize=64*1024):
        if isinstance(key, str):
            key = key.encode("utf-8");
        key = hashlib.sha256(key).digest();
        nonce = get_random_bytes(12);
        encryptor = AES.new(key, AES.MODE_GCM, nonce=nonce)
        with open(in_filename, 'rb') as infile:
            with open(out_filename, 'wb') as outfile:
                outfile.write(nonce)
                while True:
                    chunk = infile.read(chunksize)
                    if len(chunk) == 0:
                        break
                    outfile.write(encryptor.encrypt(chunk))
                outfile.write(encryptor.digest())

    @staticmethod
    def decrypt_file(key, in_filename, out_filename, chunksize=64*1024):
        if isinstance(key, str):
            key = key.encode("utf-8");
        key = hashlib.sha256(key).digest();
        total = os.path.getsize(in_filename);
        if total < 28:
            raise ValueError("Arquivo criptografado inválido (tamanho).");
        ct_len = total - 12 - 16;
        with open(in_filename, 'rb') as infile:
            nonce = infile.read(12);
            if len(nonce) != 12:
                raise ValueError("Arquivo criptografado inválido (nonce).");
            decryptor = AES.new(key, AES.MODE_GCM, nonce=nonce)
            with open(out_filename, 'wb') as outfile:
                remaining = ct_len;
                while remaining > 0:
                    chunk = infile.read(min(chunksize, remaining));
                    if len(chunk) == 0:
                        raise ValueError("Arquivo criptografado truncado.");
                    remaining -= len(chunk);
                    outfile.write(decryptor.decrypt(chunk));
                tag = infile.read(16);
                if len(tag) != 16:
                    raise ValueError("Arquivo criptografado inválido (tag).");
                decryptor.verify(tag)