#!/bin/bash

DIR=/opt/codoencrypt/

if [ "$EUID" -ne 0 ]
  then echo "Please run as root/Por favor, execute como root"
  exit 0
fi

if [ -L ${DIR} ] ; then
    echo "O diretório ${DIR} nao pode ser usado pois é um link simbólico."
    exit 0
fi

if [ ! -d ${DIR} ] ; then
    mkdir ${DIR}
fi

cp -r ../* ${DIR}
chmod +x ${DIR}local/start.sh
chmod +x ${DIR}app/install.sh
chmod +x ${DIR}app
chmod +x ${DIR}app/gui
chmod +x ${DIR}app/gui/codog

# Tokens aleatórios para o serviço local e para o servidor HTTP (CWE-798)
if command -v openssl >/dev/null 2>&1; then
    LOCAL_TOKEN=$(openssl rand -hex 24)
    HTTP_TOKEN=$(openssl rand -hex 24)
else
    LOCAL_TOKEN=$(head -c 48 /dev/urandom | od -An -tx1 | tr -d ' \n')
    HTTP_TOKEN=$(head -c 48 /dev/urandom | od -An -tx1 | tr -d ' \n')
fi

python3 - "${DIR}local/data/config.json" "$LOCAL_TOKEN" <<'EOF'
import json, sys
path, token = sys.argv[1], sys.argv[2]
cfg = json.load(open(path))
cfg["token"] = token
json.dump(cfg, open(path, "w"), indent=4)
EOF

python3 - "${DIR}http/data/config.json" "$HTTP_TOKEN" <<'EOF'
import json, sys
path, token = sys.argv[1], sys.argv[2]
cfg = json.load(open(path))
cfg["token"] = token
json.dump(cfg, open(path, "w"), indent=4)
EOF

chmod 600 ${DIR}local/data/config.json
chmod 600 ${DIR}http/data/config.json
chmod 700 ${DIR}http/uploads 2>/dev/null || true

echo "-----------------<APT>-----------------"
apt update -y
apt install cryptsetup -y
apt install python3-pip -y
echo "-----------------<PIP>-----------------"
# para DEBIAN precisa do --break-system-packages para os outros OSs não
if [ ! -f /etc/pip.conf ] ; then
    touch /etc/pip.conf
    echo '[global]' > /etc/pip.conf
    echo 'break-system-packages = true' >> /etc/pip.conf
fi

pip3 install dropbox
pip3 install mega.py
pip3 install tenacity==8.5.0
pip3 install requests
pip3 install pycryptodome

echo "-----------------<SYSTEMCTL>-----------------"
echo "[Unit]" > /etc/systemd/system/kfm_codo.service
echo "Description=Codoencrypt" >> /etc/systemd/system/kfm_codo.service
echo "[Service]" >> /etc/systemd/system/kfm_codo.service
echo "Environment=SUDO_USER=$SUDO_USER" >> /etc/systemd/system/kfm_codo.service
echo "UMask=0077" >> /etc/systemd/system/kfm_codo.service
echo "ExecStart=python3 ${DIR}local/server.py" >> /etc/systemd/system/kfm_codo.service
echo "[Install]" >> /etc/systemd/system/kfm_codo.service
echo "WantedBy=multi-user.target" >> /etc/systemd/system/kfm_codo.service

systemctl daemon-reload
systemctl enable kfm_codo.service
systemctl start kfm_codo.service