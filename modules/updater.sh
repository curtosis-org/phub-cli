#!/usr/bin/env bash

PHUBCLI_REPO='https://github.com/curtosis-org/phub-cli.git'
PHUBCLI_API='https://api.github.com/repos/curtosis-org/phub-cli/commits/main'

check_for_update() {
    local local_hash remote_hash
    if [[ -f $DIR/.version ]]; then
        IFS= read -r local_hash < "$DIR/.version" || return 1
    elif [[ -e $DIR/.git ]]; then
        local_hash=$(git -C "$DIR" rev-parse --verify HEAD 2>/dev/null) || return 1
    fi
    [[ $local_hash =~ ^[[:xdigit:]]{40}$ ]] || return 1

    remote_hash=$(curl -fsS --max-time 4 -H 'Accept: application/vnd.github.sha' \
        "$PHUBCLI_API" 2>/dev/null) || return 1
    [[ $remote_hash =~ ^[[:xdigit:]]{40}$ && $remote_hash != "$local_hash" ]]
}

do_update() (
    local tmpdir install_prefix installed_hash downloaded_hash
    local -a installer=(bash ./install.sh)
    if [[ $DIR == */share/phub-cli && -f $DIR/.version ]]; then
        install_prefix=${DIR%/share/phub-cli}
    else
        install_prefix=${PHUBCLI_PREFIX:-${PREFIX:-/usr/local}}
    fi
    if [[ $install_prefix == /usr/local && $EUID != 0 ]]; then
        installer=(sudo env "PHUBCLI_PREFIX=$install_prefix" "${installer[@]}")
    fi

    tmpdir=$(mktemp -d) || return 1
    trap 'rm -rf -- "$tmpdir"' EXIT
    printf '%s%s%s\n' "$UI_ACCENT" 'Downloading latest version…' "$UI_RESET"
    if ! git clone --depth 1 --branch main "$PHUBCLI_REPO" "$tmpdir"; then
        printf '%s\n' 'Failed to download the update.' >&2
        return 1
    fi

    if [[ -f $DIR/.version ]] && IFS= read -r installed_hash < "$DIR/.version"; then
        downloaded_hash=$(git -C "$tmpdir" rev-parse --verify HEAD) || return 1
        if [[ $downloaded_hash == "$installed_hash" ]]; then
            printf '%s\n' 'Already up to date.'
            return 1
        fi
    fi

    cd -- "$tmpdir" || return 1
    if ! PHUBCLI_PREFIX=$install_prefix "${installer[@]}"; then
        printf '%s\n' 'Update failed during installation.' >&2
        return 1
    fi

    printf '%s%s%s\n' "$UI_ACCENT" 'Updated successfully. Restart phub-cli to use the new version.' "$UI_RESET"
)
