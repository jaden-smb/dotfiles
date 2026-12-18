# Responsive Fastfetch: the startup greeting and the ff commands. Sourced by .zshrc.
#
#   ff            print the largest layout that fits the current terminal
#   ff-full       large Rimuru image, detailed system information, 2-row palette
#   ff-medium     small Rimuru image, short labels and values, compact palette
#   ff-narrow     no image or palette: OS, kernel, uptime, CPU, memory
#   ff-minimal    no image or palette: OS, kernel, uptime, memory
# Extra arguments go to fastfetch, e.g. `ff-full --pipe`. ff-compact is the old
# name of ff-medium. A layout forced into a narrower terminal is clipped, not wrapped.
#
# Width. Every value in the layouts (config/fastfetch/*.jsonc) is cut to a fixed
# budget with fastfetch's {value:-N} truncation, so a layout's width is known in
# advance: logo area (left padding + image or ASCII logo + right padding) + label
# column + value budget. A layout is used only when that plus a 2-column margin
# fits; the tests render every layout and check it.
#
# Resizing. Fastfetch prints static text and Ghostty cannot re-run it. When
# Hyprland later narrows a window below a layout's width, Ghostty rewraps the
# printed lines and an image beside them no longer lines up. The greeting
# therefore stops at the medium layout (Rimuru, 49 columns), which survives one
# split of a full-width window; where medium does not fit it is the narrow text
# layout. FF_GREETING=narrow keeps every greeting text-only and split-proof.
# Nothing re-runs on resize. To redraw, run `ff` again: it only appends, never
# clears the screen or scrollback (Ctrl+L first for a clean screen).
#
# The logo is the PNG in FF_LOGO (default ~/Pictures/logos/rimuru.png), sent to
# the terminal through the Kitty graphics protocol with the image data inline.
# That works in Ghostty or Kitty directly and inside herdr, which draws Kitty
# images from its panes itself. (Fastfetch's own kitty-direct passes only a file
# path, which herdr does not draw, and its kitty type waits two seconds for a
# terminal reply.) The escape sequence is built once per image and box with
# base64 and kept in ~/.cache/fastfetch-logo; fastfetch prints it as a "raw"
# logo. Elsewhere, such as over SSH, inside tmux or Zellij, piped, or when the
# file is missing, full and medium keep their Arch ASCII logo.
#
# FF_GREETING: largest greeting layout: full, medium (default), narrow, minimal or off.
# FF_LOGO='' always uses the ASCII logo. Set either in ~/.zshenv for one machine.

# Image boxes in terminal cells: columns rows top-padding left-padding right-padding.
# The terminal stretches the image to fill its box, so each box has the
# image's own shape:
# rimuru.png is 2063x1518 (1.359:1) and a Ghostty cell is 10x21 px (2.1:1), so
# rows = columns / 2.854; 40x14 and 17x6 are within 1%. Both sizes are always
# given: fastfetch needs them to place a raw logo. Another image or font size
# needs new boxes.
typeset -gA _ff_logo_box=(full '40 14 3 1 3' medium '17 6 1 1 2')

# Widest logo area in columns (image or ASCII, with padding), label column and
# value budget, as set in each layout's jsonc. The ASCII logos are narrower
# (41 and 18 columns), so the image sizes decide.
typeset -gA _ff_logo_cols=(full 44 medium 20 narrow 0 minimal 0)
typeset -gA _ff_label_cols=(full 10 medium 8 narrow 8 minimal 7)
typeset -gA _ff_value_cols=(full 44 medium 24 narrow 24 minimal 24)
typeset -ga _ff_layouts=(full medium narrow minimal)

# Columns a layout needs, margin included: full 100, medium 54, narrow 34, minimal 33.
typeset -gA _ff_min_cols
() {
    local layout
    for layout in $_ff_layouts; do
        _ff_min_cols[$layout]=$(( _ff_logo_cols[$layout] + _ff_label_cols[$layout] + _ff_value_cols[$layout] + 2 ))
    done
}

# Set REPLY to the largest layout that fits $1 columns and is no larger than $2.
# Fails, leaving REPLY empty, when nothing fits or $2 is not a layout (e.g. "off").
_ff_pick() {
    local cols=$1 cap=${2:-full} layout allowed=0
    REPLY=
    [[ $cap == compact ]] && cap=medium
    [[ $cols == <-> ]] || return 1
    for layout in $_ff_layouts; do
        [[ $layout == $cap ]] && allowed=1
        if (( allowed && cols >= _ff_min_cols[$layout] )); then
            REPLY=$layout
            return 0
        fi
    done
    return 1
}

# Set REPLY to the terminal's width now. $COLUMNS can be stale: zsh applies a
# resize only at the prompt or after a command exits, so a shell that is still
# starting while Hyprland tiles its new window, or that runs ff from a script,
# still sees the old width. stty asks the terminal itself (one short process).
_ff_columns() {
    local size
    REPLY=$COLUMNS
    [[ -t 1 ]] || return 0
    { size=$(command stty size 0<&3 2>/dev/null) } 3>&1 || return 0
    [[ $size == <->' '<-> ]] && REPLY=${size#* }
    return 0
}

# Set REPLY to the wallpaper accent from the theme tokens (config/theme/theme.py).
# Read with builtins only, so the greeting starts no extra process. Without the
# tokens or a truecolor terminal, the layouts keep their ANSI blue, which is the
# default accent.
_ff_accent() {
    local line file=${XDG_CACHE_HOME:-$HOME/.cache}/theme/tokens.json
    REPLY=
    [[ $COLORTERM == (truecolor|24bit) && -r $file ]] || return 1
    while IFS= read -r line; do
        if [[ $line =~ '"accent": *"(#[0-9a-fA-F]{6})"' ]]; then
            REPLY=$match[1]
            return 0
        fi
    done < $file
    return 1
}

# Set REPLY to the logo image when this terminal can draw it, from the
# environment only: output to the terminal itself, not over SSH, and either a
# herdr pane (HERDR_ENV=1; herdr draws Kitty images in Ghostty) or Ghostty or
# Kitty with no tmux or Zellij in between.
_ff_image() {
    local image=${FF_LOGO-$HOME/Pictures/logos/rimuru.png}
    REPLY=
    [[ -n $image && -r $image && -t 1 ]] || return 1
    [[ -z $SSH_CONNECTION$SSH_TTY ]] || return 1
    if [[ $HERDR_ENV != 1 ]]; then
        [[ $TERM == (xterm-ghostty|xterm-kitty) && -z $TMUX$ZELLIJ ]] || return 1
    fi
    REPLY=${image:A}
}

# Set REPLY to a file holding the Kitty graphics escape that draws image $1 in a
# box of $2 columns by $3 rows: the PNG inline (t=d, the default), in 4096-byte
# base64 chunks as the protocol requires, with q=2 so the terminal sends no
# reply. Rebuilt only when missing or older than the image; the image itself is
# only read. Fails if the cache cannot be written.
_ff_logo_file() {
    local image=$1 cols=$2 rows=$3 dir=${XDG_CACHE_HOME:-$HOME/.cache}/fastfetch-logo
    local file data more i
    file=$dir/${${image#/}//[^A-Za-z0-9._-]/_}-${cols}x${rows}.kitty
    REPLY=$file
    [[ -s $file && $file -nt $image ]] && return 0
    [[ -d $dir ]] || command mkdir -p -- $dir || return 1
    data=$(command base64 -w0 < $image) && [[ -n $data ]] || return 1
    {
        for (( i = 1; i <= $#data; i += 4096 )); do
            more=$(( i + 4096 <= $#data ))
            if (( i == 1 )); then
                print -rn -- $'\e_Ga=T,f=100,q=2,c='$cols,r=$rows,m=$more\;${data[i,i+4095]}$'\e\\'
            else
                print -rn -- $'\e_Gm='$more\;${data[i,i+4095]}$'\e\\'
            fi
        done
    } > $file.$$ && command mv -f -- $file.$$ $file || { command rm -f -- $file.$$; return 1; }
}

# Print one layout: _ff_run full|medium|narrow|minimal [fastfetch arguments...]
_ff_run() {
    local layout=$1 dir=${XDG_CONFIG_HOME:-$HOME/.config}/fastfetch
    local -a colors logo box
    shift
    if (( ! $+commands[fastfetch] )); then
        print -u2 'ff: fastfetch is not installed'
        return 127
    fi
    if _ff_accent; then
        colors=(--color-keys $REPLY --color-title $REPLY --logo-color-1 $REPLY --logo-color-2 $REPLY)
    fi
    if [[ -n $_ff_logo_box[$layout] ]] && _ff_image; then
        box=(${=_ff_logo_box[$layout]})
        if _ff_logo_file $REPLY $box[1] $box[2]; then
            logo=(--logo-type raw --logo $REPLY --logo-width $box[1] --logo-height $box[2]
                  --logo-padding-top $box[3] --logo-padding-left $box[4] --logo-padding-right $box[5])
        fi
    fi
    [[ $layout == full ]] && layout=config
    fastfetch --config $dir/$layout.jsonc $colors $logo "$@"
}

ff() {
    local cols
    _ff_columns
    cols=$REPLY
    if ! _ff_pick $cols; then
        print -u2 "ff: too narrow ($cols cols)"
        return 1
    fi
    _ff_run $REPLY "$@"
}
ff-full() { _ff_run full "$@" }
ff-medium() { _ff_run medium "$@" }
ff-compact() { _ff_run medium "$@" }
ff-narrow() { _ff_run narrow "$@" }
ff-minimal() { _ff_run minimal "$@" }

# The startup greeting: only on a terminal, and silent when nothing fits.
_ff_greeting() {
    [[ -t 1 ]] || return 0
    _ff_columns
    _ff_pick $REPLY ${FF_GREETING:-medium} || return 0
    _ff_run $REPLY
}
