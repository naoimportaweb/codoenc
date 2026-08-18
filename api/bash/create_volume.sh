#!/bin/bash
# ./create_volume.sh
# Criar um volume virtual criptografado, o usuario nao sabe a senha
# do volume para evitar que ele seja coagido para falar.
# A senha e lida da stdin (nunca da linha de comando).

set -e

# 1 = nome do arquivo/diretorio
# 2 = tamanho em GB
NAME="$1"
SIZE="$2"

read -r PASS

dd if=/dev/urandom of=/tmp/$NAME.img bs=1M count=$(( SIZE * 120 )) status=none
chmod 600 /tmp/$NAME.img
printf '%s\n' "$PASS" | /usr/sbin/cryptsetup luksFormat --batch-mode --key-file - /tmp/$NAME.img
printf '%s\n' "$PASS" | /usr/sbin/cryptsetup open --type luks --key-file - /tmp/$NAME.img $NAME
mkfs.ext4 -q -L $NAME /dev/mapper/$NAME
/usr/sbin/cryptsetup close $NAME
printf '%s\n' "$PASS" | /usr/sbin/cryptsetup open --type luks --key-file - /tmp/$NAME.img $NAME
mkdir -p /tmp/$NAME
chmod 700 /tmp/$NAME
mount /dev/mapper/$NAME /tmp/$NAME
echo "Sucesso" > /tmp/$NAME/status.txt
chown -R "$SUDO_USER:$SUDO_USER" "/tmp/$NAME/"

# REFERENCIA:
#https://serverfault.com/questions/513605/how-to-non-interactively-supply-a-passphrase-to-dmcrypt-luksformat
#https://opensource.com/article/21/4/linux-encryption