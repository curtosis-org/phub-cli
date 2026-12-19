#!/usr/bin/env bash
set -e

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
install_prefix=${PHUBCLI_PREFIX:-${PREFIX:-/usr/local}}
install_prefix=${install_prefix%/}
if [[ $install_prefix != /* ]]; then
    printf '%s\n' 'The install prefix must be an absolute path other than /.' >&2
    exit 1
fi
if [[ $install_prefix == /usr/local && $EUID != 0 ]]; then
    printf '%s\n' 'Run sudo bash install.sh, or set PHUBCLI_PREFIX to a writable directory.' >&2
    exit 1
fi

for dependency in curl fzf jq mpv python3 yt-dlp; do
    if ! command -v "$dependency" >/dev/null; then
        printf 'Missing dependency: %s\n' "$dependency" >&2
        exit 1
    fi
done
for module in bs4 requests; do
    if ! python3 -c "import $module" >/dev/null 2>&1; then
        printf 'Missing Python dependency: %s\n' "$module" >&2
        exit 1
    fi
done

bin_dir=$install_prefix/bin
share_dir=$install_prefix/share/phub-cli
mkdir -p -- "$bin_dir" "$share_dir/modules"

lock_dir=$share_dir/.install-lock
if ! mkdir -- "$lock_dir"; then
    printf 'Could not acquire the install lock at %s.\n' "$lock_dir" >&2
    exit 1
fi
trap 'rm -rf -- "$lock_dir"' EXIT
trap 'exit 1' HUP INT TERM

install -m 755 -- phub-cli modules/*.sh modules/search.py modules/videos.py "$lock_dir/"
install -m 644 -- modules/results.py modules/browser.py modules/gallery.py \
    modules/thumbnails.py modules/screen.py modules/menu.py modules/query.py "$lock_dir/"
if command -v termux-fix-shebang >/dev/null; then
    termux-fix-shebang "$lock_dir/phub-cli"
fi
if ! python3 -c 'from PIL import Image, ImageOps' 2>/dev/null; then
    printf '%s\n' 'Install Python Pillow for thumbnail previews. Text browsing is available.' >&2
fi
version=unknown
if [[ -e .git ]] && command -v git >/dev/null; then
    version=$(git rev-parse --verify HEAD) || version=unknown
fi
printf '%s\n' "$version" > "$lock_dir/.version"

# Install the shared Python module before the scripts that import it.
mv -f -- "$lock_dir/results.py" "$share_dir/modules/"
mv -f -- "$lock_dir/"*.sh "$lock_dir/"*.py "$share_dir/modules/"
mv -f -- "$lock_dir/phub-cli" "$share_dir/phub-cli"
ln -sfn -- "$share_dir/phub-cli" "$bin_dir/phub-cli"
mv -f -- "$lock_dir/.version" "$share_dir/.version"
printf 'Installed phub-cli at %s.\n' "$bin_dir/phub-cli"
