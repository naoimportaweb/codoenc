import base64
import hashlib
import os

from Crypto.Cipher import AES
from Crypto.Random import get_random_bytes

PBKDF2_ITERATIONS = 200000
WORKSPACE_MAGIC = b"CODV1"


def derive_key(password, salt):
    if isinstance(salt, str):
        salt = salt.encode("utf-8")
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS, 32)


class AESCipher(object):

    def __init__(self, key):
        if isinstance(key, bytes):
            self.key = hashlib.sha256(key).digest()
        else:
            self.key = hashlib.sha256(key.encode("utf-8")).digest()

    def encrypt(self, raw):
        nonce = get_random_bytes(12)
        cipher = AES.new(self.key, AES.MODE_GCM, nonce=nonce)
        ct, tag = cipher.encrypt_and_digest(raw.encode("utf-8"))
        return base64.b64encode(nonce + tag + ct)

    def decrypt(self, enc):
        if isinstance(enc, str):
            enc = enc.encode("utf-8")
        data = base64.b64decode(enc)
        nonce, tag, ct = data[:12], data[12:28], data[28:]
        cipher = AES.new(self.key, AES.MODE_GCM, nonce=nonce)
        return cipher.decrypt_and_verify(ct, tag).decode("utf-8")


def save_workspace(password, out_path, data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    salt = get_random_bytes(16)
    key = derive_key(password, salt)
    nonce = get_random_bytes(12)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    ct, tag = cipher.encrypt_and_digest(data)
    with open(out_path, "wb") as f:
        f.write(WORKSPACE_MAGIC + salt + nonce + tag + ct)


def load_workspace(password, in_path):
    with open(in_path, "rb") as f:
        blob = f.read()
    if not blob.startswith(WORKSPACE_MAGIC):
        raise ValueError("Formato de workspace inválido ou arquivo corrompido.")
    salt = blob[len(WORKSPACE_MAGIC):len(WORKSPACE_MAGIC) + 16]
    nonce = blob[len(WORKSPACE_MAGIC) + 16:len(WORKSPACE_MAGIC) + 28]
    tag = blob[len(WORKSPACE_MAGIC) + 28:len(WORKSPACE_MAGIC) + 44]
    ct = blob[len(WORKSPACE_MAGIC) + 44:]
    key = derive_key(password, salt)
    cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
    return cipher.decrypt_and_verify(ct, tag).decode("utf-8")