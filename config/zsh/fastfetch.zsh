# Startup and clear use the same responsive renderer as ff. Layout names cap
# the output at that size, so an explicit layout also fits a smaller window.
_ff_run() {
    local cap=$1 config_dir=${XDG_CONFIG_HOME:-$HOME/.config}/fastfetch
    shift
    if (( ! $+commands[fastfetch] )); then
        print -u2 'ff: fastfetch is not installed'
        return 127
    fi
    if (( $+commands[python3] )); then
        FF_LOGO="${FF_LOGO-$HOME/Pictures/logos/rimuru.png}" FF_ZSH_VERSION="$ZSH_VERSION" \
            command python3 -S "$config_dir/responsive.py" "$cap" "$@"
    else
        command fastfetch --config "$config_dir/minimal.jsonc" "$@"
    fi
}

ff()         { _ff_run full "$@" }
ff-full()    { _ff_run full "$@" }
ff-medium()  { _ff_run compact "$@" }
ff-compact() { _ff_run compact "$@" }
ff-narrow()  { _ff_run minimal "$@" }
ff-minimal() { _ff_run minimal "$@" }

_ff_greeting() {
    [[ -t 1 && ${FF_GREETING:-full} != off ]] || return 0
    _ff_run "${FF_GREETING:-full}"
}

# The introductory screen is owned by the first, idle ZLE prompt. Its
# temporary keymap commits it before replaying the first keystroke in the
# original keymap, including keys that invoke completion or external widgets.
_ff_intro_begin() {
    [[ $_ff_intro_state == pending && $CONTEXT == start ]] || return 0
    _ff_intro_state=normal
    if (( ${#jobstates} || ! $+functions[_ghostty_precmd] ||
          ! $+functions[_ghostty_preexec] )) || ! _ff_intro_open; then
        builtin zle -I
        _ff_greeting
        return 0
    fi
    _ff_intro_keymap=$KEYMAP
    if ! builtin zle -K ff-intro; then
        _ff_intro_close_fd
        return 0
    fi
    _ff_intro_state=visible
    _ff_intro_geometry=
    # Archive any startup output before claiming the idle viewport. Ghostty
    # only considers prompt marks on the primary screen when closing.
    print -rn -- $'\e[22J\e[H' > /dev/tty
    _ff_intro_paint
    return 0
}

_ff_intro_open() {
    # ZLE snapshots its poll descriptors before waiting for input. Register a
    # stable pipe here, before that wait, and keep it registered for this intro.
    local dir
    dir=$(command mktemp -d "${TMPDIR:-/tmp}/zsh-fastfetch.XXXXXXXX") || return 1
    local -i opened=0
    if command mkfifo "$dir/timer" && exec {_ff_intro_fd}<> "$dir/timer"; then
        opened=1
    fi
    zf_rm -f -- "$dir/timer"
    zf_rmdir -- "$dir"
    (( opened )) || return 1
    _ff_intro_timer=0
    if ! builtin zle -F -w "$_ff_intro_fd" _ff_intro_tick; then
        exec {_ff_intro_fd}<&-
        _ff_intro_fd=
        return 1
    fi
}

_ff_intro_close_fd() {
    builtin zle -F "$_ff_intro_fd"
    exec {_ff_intro_fd}<&-
    _ff_intro_fd=
    _ff_intro_timer=0
}

_ff_intro_commit() {
    [[ $_ff_intro_state == visible ]] || return 0
    # The panel is already on the primary screen. Relinquish repainting
    # without writing to the terminal or invalidating ZLE's current prompt.
    _ff_intro_state=normal
    _ff_intro_close_fd
    return 0
}

_ff_intro_key() {
    local keys=$KEYS
    _ff_intro_commit
    builtin zle -K "$_ff_intro_keymap"
    builtin zle -U -- "$keys"
}

_ff_intro_schedule() {
    [[ $_ff_intro_state == visible ]] && (( ! _ff_intro_timer )) || return 0
    _ff_intro_timer=1
    _ff_intro_wait_generation=$_ff_intro_generation
    (zselect -t 10; builtin print -ru "$_ff_intro_fd" -- .) &!
}

_ff_intro_tick() {
    local tick
    IFS= read -r -u "$1" tick
    _ff_intro_timer=0
    [[ $_ff_intro_state == visible ]] || return 0
    if (( _ff_intro_wait_generation != _ff_intro_generation )); then
        _ff_intro_schedule
    else
        _ff_intro_paint
    fi
    return 0
}

_ff_intro_paint() {
    local frame generation=$_ff_intro_generation
    local -i render_status
    frame=$(FF_INTRO=1 FF_INTRO_GEOMETRY=$_ff_intro_geometry \
        _ff_run "${FF_GREETING:-full}" 3> /dev/tty)
    render_status=$?
    if (( render_status == 75 || generation != _ff_intro_generation )); then
        _ff_intro_schedule
    elif (( render_status == 0 )) && [[ -n $frame ]]; then
        _ff_intro_geometry=${frame%%$'\n'*}
        builtin zle -I
        print -rn -- "${frame#*$'\n'}" > /dev/tty
    fi
    return 0
}

_ff_intro_preexec() {
    _ff_intro_commit
    _ff_intro_command=$1
}

# Ghostty's close check uses prompt marks, not the shell's job table.
# On a prompt with jobs, replace the final input mark with an output mark.
# Ghostty clears the prompt row's mark on OSC 133 C at column zero.
_ff_jobs_prompt() {
    [[ $CONTEXT == start && -o promptpercent && $PS1 != *"$_ff_jobs_mark" ]] || return 0
    (( ${#jobstates} && $+functions[_ghostty_precmd] )) || return 0
    PS1+=$_ff_jobs_mark
    builtin zle reset-prompt
}

_ff_jobs_unmark() {
    PS1=${PS1%"$_ff_jobs_mark"}
}

_ff_clear() {
    command clear -x "$@" || return
    if [[ $_ff_intro_state == normal && $_ff_intro_command == clear &&
          -t 1 && ${FF_GREETING:-full} != off ]] &&
       (( ! ${#jobstates} )); then
        _ff_intro_state=pending
    elif (( $+commands[fastfetch] )); then
        _ff_greeting
    fi
}

_ff_start() {
    (( $+commands[fastfetch] )) || return 0
    [[ ${FF_GREETING:-full} == (full|wide|medium|compact|narrow|minimal) ]] || return 0
    if [[ -n $_ff_intro_state ]]; then
        _ff_greeting
        return
    fi
    if [[ $TERM != xterm-ghostty || -z $GHOSTTY_SURFACE_ID ||
          $_FF_GREETING_SURFACE == "$GHOSTTY_SURFACE_ID" ||
          -n $TMUX$ZELLIJ$SSH_CONNECTION$SSH_TTY$HERDR_ENV ||
          ! -t 0 || ! -t 1 || ! -o zle ]] ||
       (( ! $+commands[python3] || $+functions[TRAPWINCH] )); then
        _ff_greeting
        return
    fi

    # A string trap is not listed in the functions table. Read the live trap
    # table without running trap in a subshell, which resets string traps.
    if ! zmodload zsh/zselect || ! zmodload zsh/parameter ||
       ! zmodload -F zsh/files b:zf_rm b:zf_rmdir; then
        _ff_greeting
        return
    fi
    local snapshot
    snapshot=$(command mktemp "${TMPDIR:-/tmp}/zsh-fastfetch-traps.XXXXXXXX") || { _ff_greeting; return; }
    builtin trap >| "$snapshot"
    local traps=$(<"$snapshot")
    zf_rm -f -- "$snapshot"
    if [[ $traps == *' WINCH'* || $traps == *' SIGWINCH'* ]]; then
        _ff_greeting
        return
    fi

    typeset -gx _FF_GREETING_SURFACE=$GHOSTTY_SURFACE_ID
    typeset -g _ff_intro_state=pending _ff_intro_geometry= _ff_intro_fd=
    typeset -g _ff_jobs_mark=$'%(1j.%{\e7\r\e]133;C\a\e8%}.)'
    typeset -gi _ff_intro_generation=0 _ff_intro_wait_generation=0 _ff_intro_timer=0
    autoload -Uz add-zle-hook-widget add-zsh-hook
    builtin bindkey -N ff-intro
    builtin zle -N _ff_intro_key
    builtin zle -N _ff_intro_tick
    builtin bindkey -M ff-intro -R $'\x00-\xff' _ff_intro_key
    add-zle-hook-widget line-init _ff_intro_begin
    add-zle-hook-widget line-init _ff_jobs_prompt
    add-zle-hook-widget line-finish _ff_intro_commit
    add-zle-hook-widget line-finish _ff_jobs_unmark
    add-zsh-hook preexec _ff_intro_preexec
    add-zsh-hook zshexit _ff_intro_commit
    function TRAPWINCH {
        if [[ $_ff_intro_state == visible ]]; then
            (( ++_ff_intro_generation ))
            _ff_intro_schedule
        fi
        return 0
    }
    if (( ! $+functions[TRAPCHLD] )) &&
       [[ $traps != *' CHLD'* && $traps != *' SIGCHLD'* ]]; then
        function TRAPCHLD {
            if [[ $PS1 == *"$_ff_jobs_mark" ]] &&
               (( ! ${#jobstates} )) && builtin zle; then
                _ff_jobs_unmark
                builtin zle reset-prompt
            fi
            return 0
        }
    fi
}
