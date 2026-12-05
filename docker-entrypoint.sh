#!/bin/sh
# The data volume is root-owned. Make it writable, then drop to the archive user.
set -e
mkdir -p /data/whisper /data/huggingface
chown -R archive:archive /data
exec runuser -u archive -- "$@"
