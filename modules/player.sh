#!/usr/bin/env bash

play_video() {
    local viewkey=$1 mode=${2:-window}
    local -a player=(mpv)
    local -a options=(
        --profile=fast
        --hwdec=auto
        --cache=yes
        --cache-secs=10
        --ytdl-format='bestvideo[height<=1080]+bestaudio/best'
    )

    if [[ -n ${PHUBCLI_COOKIES_FROM_BROWSER:-} ]]; then
        options+=("--ytdl-raw-options-append=cookies-from-browser=$PHUBCLI_COOKIES_FROM_BROWSER")
    fi
    if [[ $mode == terminal || $mode == text || ( -n ${TERMUX_VERSION:-} && -z ${DISPLAY:-} && -z ${WAYLAND_DISPLAY:-} ) ]]; then
        player=(env CACA_DRIVER=ncurses mpv)
        if [[ $mode == terminal && ( -n ${KITTY_WINDOW_ID:-} || ${TERM:-} == xterm-kitty ) ]]; then
            options+=('--vo=kitty,caca,tct')
        else
            options+=('--vo=caca,tct')
        fi
        options+=(--msg-level=statusline=no)
    fi

    printf '%s%s%s\n' "$UI_ACCENT" 'Launching player…' "$UI_RESET"
    "${player[@]}" "${options[@]}" -- "https://www.pornhub.com/view_video.php?viewkey=$viewkey"
}

download_video() {
    local viewkey=$1 quality=$2 format
    local download_dir=${PHUBCLI_DOWNLOAD_DIR:-$HOME/Videos/phub-cli}
    local -a cookie_options=()

    case "$quality" in
        2) format='bestvideo[height<=720]+bestaudio/best[height<=720]' ;;
        3) format='bestvideo[height<=480]+bestaudio/best[height<=480]' ;;
        4) format='bestvideo[height<=360]+bestaudio/best[height<=360]' ;;
        *) format='bestvideo+bestaudio/best' ;;
    esac
    if [[ -n ${PHUBCLI_COOKIES_FROM_BROWSER:-} ]]; then
        cookie_options=(--cookies-from-browser "$PHUBCLI_COOKIES_FROM_BROWSER")
    fi

    mkdir -p -- "$download_dir" || return 1
    printf '%s%s%s%s\n' "$UI_ACCENT" 'Downloading to ' "$UI_RESET" "$download_dir"
    yt-dlp ${cookie_options[@]+"${cookie_options[@]}"} \
        -f "$format" -P "$download_dir" -o '%(title)s.%(ext)s' \
        --no-playlist --progress -- "https://www.pornhub.com/view_video.php?viewkey=$viewkey"
}

open_in_browser() {
    local url="https://www.pornhub.com/view_video.php?viewkey=$1"

    if command -v termux-open-url >/dev/null; then
        termux-open-url "$url"
    elif command -v xdg-open >/dev/null; then
        xdg-open "$url" &
    elif command -v open >/dev/null; then
        open "$url" &
    else
        printf '%s\n' 'No browser opener found.' >&2
        return 1
    fi
}

post_action() {
    local selection
    while :; do
        clear
        selection=$("$1") || exit 10
        case "$selection" in
            1) return 0 ;;
            2) return 1 ;;
            3) return 2 ;;
            q|Q) clear; exit 10 ;;
        esac
    done
}

video_actions() {
    local viewkey=$1 selection=${2:-} mode quality next
    while :; do
        clear
        if [[ -z $selection ]]; then
            selection=$(pre_play_menu) || exit 10
        fi
        case "$selection" in
            1|4|5)
                mode=window
                [[ $selection == 4 ]] && mode=terminal
                [[ $selection == 5 ]] && mode=text
                while :; do
                    clear
                    if ! play_video "$viewkey" "$mode"; then
                        pause_menu 'Playback failed. See the player output above.'
                        return 0
                    fi
                    post_action post_play_menu
                    next=$?
                    case "$next" in
                        1) return 0 ;;
                        2) return 1 ;;
                    esac
                done
                ;;
            2)
                while :; do
                    clear
                    quality=$(quality_menu) || exit 10
                    case "$quality" in
                        b|B) break ;;
                        1|2|3|4)
                            clear
                            if ! download_video "$viewkey" "$quality"; then
                                pause_menu 'Download failed. See the downloader output above.'
                                return 0
                            fi
                            post_action post_download_menu
                            next=$?
                            case "$next" in
                                1) return 0 ;;
                                2) return 1 ;;
                            esac
                            ;;
                    esac
                done
                ;;
            3) open_in_browser "$viewkey" || pause_menu ;;
            b|B) return 0 ;;
        esac
        selection=
    done
}

# The browser runs each action in the foreground with the terminal restored.
if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    source "$(dirname -- "$0")/ui.sh" || exit 1
    video_actions "$@"
fi
