#!/usr/bin/env bash

if [[ -t 1 && -z ${NO_COLOR+x} && ${TERM:-dumb} != dumb ]]; then
    UI_ACCENT=$'\033[38;5;215m'
    UI_MUTED=$'\033[38;5;246m'
    UI_BOLD=$'\033[1m'
    UI_BLINK=$'\033[5m'
    UI_RESET=$'\033[0m'
else
    UI_ACCENT='' UI_MUTED='' UI_BOLD='' UI_BLINK='' UI_RESET=''
fi

ui_menu() {
    local title=$1 title_effect=$2 cols width indent divider
    shift 2

    cols=$(tput cols 2>/dev/null) || cols=80
    [[ $cols =~ ^[0-9]+$ && $cols -gt 4 ]] || cols=80
    width=44
    (( width <= cols - 4 )) || width=$((cols - 4))
    printf -v indent '%*s' "$(((cols - width) / 2))" ''
    printf -v divider '%*s' "$width" ''

    printf '\n%s%s%s%s%s\n' "$indent" "$UI_BOLD" "$title_effect" "$title" "$UI_RESET"
    printf '%s%s%s%s\n\n' "$indent" "$UI_MUTED" "${divider// /─}" "$UI_RESET"
    while (( $# )); do
        printf '%s%s%s%s  %s\n' "$indent" "$UI_ACCENT" "$1" "$UI_RESET" "$2"
        shift 2
    done
    printf '\n'
}

show_home() {
    local update_label='Update phub-cli'
    [[ $PHUBCLI_UPDATE_AVAILABLE == 1 ]] && update_label='Update available'
    read_menu_choice 'phub-cli' \
        1 'Browse categories' 2 'Search videos' U "$update_label" Q 'Quit'
}

read_menu_choice() {
    local selection title_effect=''
    if [[ -n ${KITTY_WINDOW_ID:-} || ${TERM:-} == xterm-kitty ]]; then
        # The menu draws on the terminal and returns the selected key on fd 3.
        python3 "$(dirname -- "${BASH_SOURCE[0]}")/menu.py" "$@" 3>&1 >/dev/tty </dev/tty
        return
    fi
    if [[ $1 == phub-cli && ${PHUBCLI_BLINK:-0} == 1 ]]; then
        title_effect=$UI_BLINK
    fi
    ui_menu "$1" "$title_effect" "${@:2}" > /dev/tty
    read -r -p 'Select option: ' selection </dev/tty || return 1
    printf '%s\n' "$selection"
}

pre_play_menu() {
    local -a choices=(1 'Watch' 2 'Download' 3 'Open in browser' 4 'Watch in terminal')
    if [[ -n ${KITTY_WINDOW_ID:-} || ${TERM:-} == xterm-kitty ]]; then
        choices+=(5 'Watch as text')
    fi
    read_menu_choice 'Video actions' "${choices[@]}" B 'Back'
}

quality_menu() {
    read_menu_choice 'Download quality' \
        1 'Best available' 2 'Up to 720p' 3 'Up to 480p' 4 'Up to 360p' B 'Back'
}

post_play_menu() {
    read_menu_choice 'Playback finished' \
        1 'Replay' 2 'Back to results' 3 'Home' Q 'Quit'
}

post_download_menu() {
    read_menu_choice 'Download complete' \
        1 'Download another quality' 2 'Back to results' 3 'Home' Q 'Quit'
}

pause_menu() {
    if [[ -n ${1:-} ]]; then
        printf '%s\n' "$1" >&2
    fi
    read -r -p 'Press Enter to return to the menu... ' _ </dev/tty || exit 0
}
