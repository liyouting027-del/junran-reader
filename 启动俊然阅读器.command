#!/bin/zsh
set -eu
cd "${0:A:h}"
if [[ -d "$PWD/俊然阅读器/俊然阅读器.app" && -d "$PWD/俊然阅读器/资料库" ]]; then
  exec /usr/bin/open "$PWD/俊然阅读器/俊然阅读器.app"
fi
exec /usr/bin/open "$PWD/俊然阅读器.app"
