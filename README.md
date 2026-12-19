# phub-cli

Browse Pornhub from your terminal. Search by keyword or category, enlarge a thumbnail with **Space**, then click to watch in mpv or press **T** to play inside Kitty.

[Install](#install) · [Controls](#controls) · [Settings](#settings) · [Troubleshooting](#troubleshooting) · [Development](#development)

![Kitty showing six sample results with thumbnails, titles, durations, view counts and uploaders](docs/images/gallery.png)

*The screenshots use fictional listings and [GNOME sample photos](https://github.com/GNOME/gnome-control-center/tree/main/panels/system/users/data/faces). The live catalogue contains adult content. For adults only.*

## Install

### Ubuntu and Debian

Install the tools, clone the repository and put the launcher in your user account.

```bash
sudo apt install git curl jq fzf mpv yt-dlp ffmpeg python3 python3-bs4 python3-requests kitty python3-pil
git clone https://github.com/curtosis-org/phub-cli.git
cd phub-cli
PHUBCLI_PREFIX="$HOME/.local" bash install.sh
export PATH="$HOME/.local/bin:$PATH"
phub-cli
```

If your shell does not already include `~/.local/bin`, add the `export` line to your shell profile. For a system-wide install, run `sudo bash install.sh` from the checkout instead.

### Other platforms

The core tools are Bash, curl, jq, fzf, mpv, yt-dlp and Python 3 with Beautiful Soup and Requests. Git handles updates. FFmpeg joins separate audio and video downloads. The gallery also needs Kitty and Pillow with WebP support.

<details>
<summary><strong>Arch Linux and Fedora</strong></summary>

On Arch Linux, install the packages with pacman.

```bash
sudo pacman -S git curl jq fzf mpv yt-dlp ffmpeg python python-beautifulsoup4 python-requests kitty python-pillow
```

On Fedora, use DNF.

```bash
sudo dnf install git curl jq fzf mpv yt-dlp python3 python3-beautifulsoup4 python3-requests kitty python3-pillow
```

Then follow the commands above starting at `git clone`.

</details>

<details>
<summary><strong>macOS with Homebrew</strong></summary>

```bash
brew install git fzf jq mpv yt-dlp ffmpeg python
brew install --cask kitty
python3 -m venv "$HOME/.local/share/phub-cli-venv"
source "$HOME/.local/share/phub-cli-venv/bin/activate"
python3 -m pip install beautifulsoup4 requests pillow
```

Follow the commands above starting at `git clone`. In new shells, activate that Python environment before running `phub-cli`. Open Kitty for the gallery.

</details>

<details>
<summary><strong>Termux</strong></summary>

```bash
pkg install git curl jq fzf mpv python python-yt-dlp termux-tools
python3 -m pip install beautifulsoup4 requests
git clone https://github.com/curtosis-org/phub-cli.git
cd phub-cli
bash install.sh
phub-cli
```

The installer uses Termux's `$PREFIX`. With no graphical display, **Watch** uses mpv's text output.

</details>

## Controls

Run `phub-cli` for the home menu or `phub-cli 'search terms'` to open results directly. Choose **1** to browse categories or **2** to search. In Kitty, **Tab** requests suggestions from the site. Use **↑** and **↓** to select a suggestion and **Enter** to search.

| Home menu | Enlarged preview |
| --- | --- |
| ![Home menu with Browse categories selected](docs/images/home.png) | ![An enlarged sample thumbnail of a mountain at sunset](docs/images/enlarged.png) |

### Kitty gallery

Local Ptyxis and GNOME Terminal sessions open a Kitty window automatically when available. The grid loads visible thumbnails first. Pause on a result or press **Space** and the app checks for a higher-resolution cover. The available resolution depends on the source.

| Key or gesture | Action |
| --- | --- |
| Arrow keys or mouse wheel | Move the selection |
| **Space** | Switch between the grid and the enlarged preview |
| Click a result or **W** | Play in an mpv window |
| **T** | Play in the terminal using Kitty graphics when supported |
| **Enter** | Choose playback, download, browser or text playback |
| **D** | Download at the best available quality or limit to 720p, 480p or 360p |
| **/** | Filter titles on the current page |
| **PgUp** / **PgDn** | Go to the previous or next page |
| **Esc** | Clear the filter, close the preview or return home |

Downloads go to `~/Videos/phub-cli` by default. After playback, choose **Replay**, **Back to results** or **Home**.

### Text mode

Other terminals use an fzf list. Type to filter, press **Enter** for actions or **Esc** to return. In the search history picker, **Alt+Enter** submits exactly what you typed. **Watch in terminal** uses mpv's `caca` or `tct` text output when Kitty graphics are unavailable.

## Settings

Set a variable for one run, for example `PHUBCLI_THUMBNAILS=0 phub-cli`.

| Variable | Effect |
| --- | --- |
| `PHUBCLI_KITTY=0` | Stay in the current terminal |
| `PHUBCLI_THUMBNAILS=0` | Use the text list and skip preview requests |
| `PHUBCLI_DOWNLOAD_DIR="$HOME/Videos"` | Choose where downloads go |
| `PHUBCLI_COOKIES_FROM_BROWSER=firefox` | Let yt-dlp read that browser's cookies for playback and downloads |
| `PHUBCLI_FZF_THEME=0` | Keep your own fzf theme |
| `NO_COLOR=1` | Disable menu and fzf colors |
| `PHUBCLI_BLINK=1` | Blink the title on the text home screen |

**Privacy.** Browser cookies are opt-in. The app keeps recent searches in memory for the session. Search terms may appear in process listings, and queries typed at the shell may remain in shell history. Opening the gallery requests images from the site. Pressing **Tab** in Kitty sends the current search text to its suggestion service.

## Updates and removal

The app checks GitHub for updates at startup. Choose **U** on the home menu to install the latest `main` into the current installation directory, then restart the app.

To remove a user-local install, run this from your checkout.

```bash
PHUBCLI_PREFIX="$HOME/.local" bash uninstall.sh
```

For system-wide or Termux installs, run `bash uninstall.sh` with the same prefix you used to install. Your downloaded videos stay in place.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Only a text list appears | Launch in Kitty. Check Pillow with `python3 -c 'from PIL import features; print(features.check("webp"))'`. It should print `True`. |
| Playback fails | Check the player message above the prompt. Run `mpv --version` and `yt-dlp --version`, then update them if needed. |
| Terminal playback shows text | Run `mpv --vo=help` and look for `kitty`. You can still use **W** for a separate player window. |
| A category fails to load | Try **U** to get the latest category links and parser fixes. If it persists, [report the category, page and error](https://github.com/curtosis-org/phub-cli/issues/new?template=bug_report.md). Omit cookies and personal details. |

## Development

From a checkout with the dependencies installed, run the launcher or the offline tests.

```bash
./phub-cli
python3 -B -m unittest discover -s tests -v
```

Inspired by [ani-cli](https://github.com/pystardust/ani-cli). Distributed under the [GNU GPL v3](LICENSE).
