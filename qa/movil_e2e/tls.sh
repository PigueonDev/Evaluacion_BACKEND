#!/usr/bin/env bash
set -euo pipefail
work=$1
umask 077
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -sha256     -subj '/CN=Autoridad Sintetica SGR iOS' -keyout "$work/root.key" -out "$work/root.crt"
openssl req -new -newkey rsa:2048 -nodes -sha256 -subj '/CN=localhost'     -keyout "$work/server.key" -out "$work/server.csr"
printf '%s\n' 'subjectAltName=DNS:localhost,IP:127.0.0.1' 'extendedKeyUsage=serverAuth' > "$work/tls.ext"
openssl x509 -req -in "$work/server.csr" -CA "$work/root.crt" -CAkey "$work/root.key" -CAcreateserial     -out "$work/server.crt" -days 2 -sha256 -extfile "$work/tls.ext"
