#!/bin/bash

# $1 path do volume montado
# $2 nome do mapeamento luks
umount "$1"
cryptsetup luksClose "$2"