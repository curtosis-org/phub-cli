#!/usr/bin/env bash
set -e

install_prefix=${PHUBCLI_PREFIX:-${PREFIX:-/usr/local}}
install_prefix=${install_prefix%/}
if [[ $install_prefix != /* ]]; then
    printf '%s\n' 'The install prefix must be an absolute path other than /.' >&2
    exit 1
fi

remove=(rm)
if [[ $install_prefix == /usr/local && $EUID != 0 ]]; then
    remove=(sudo rm)
fi
"${remove[@]}" -f -- "$install_prefix/bin/phub-cli"
"${remove[@]}" -rf -- "$install_prefix/share/phub-cli"
printf '%s\n' 'phub-cli uninstalled.'
