# Interactive zsh. ZDOTDIR=~/.config/zsh is set in ~/.zshenv.
# Plugins and tools come from the official repositories; each is skipped when missing.

# ── Paths ─────────────────────────────────────────────────────────────────────
export ANDROID_HOME="$HOME/Android/Sdk"
typeset -U path
path=(
    "$HOME/.local/bin"
    "$ANDROID_HOME/cmdline-tools/latest/bin"
    "$ANDROID_HOME/platform-tools"
    "$ANDROID_HOME/emulator"
    $path
)

# ── History ───────────────────────────────────────────────────────────────────
# atuin (below) keeps the searchable history; this file backs plain zsh recall.
HISTFILE="${XDG_STATE_HOME:-$HOME/.local/state}/zsh/history"
mkdir -p "${HISTFILE:h}"
HISTSIZE=50000
SAVEHIST=50000
setopt extended_history share_history hist_ignore_dups hist_ignore_space hist_reduce_blanks

# ── Shell options ─────────────────────────────────────────────────────────────
setopt auto_cd interactive_comments no_beep

# ── Completion ────────────────────────────────────────────────────────────────
zmodload zsh/complist
autoload -Uz compinit
_zcompdump="${XDG_CACHE_HOME:-$HOME/.cache}/zsh/zcompdump-$ZSH_VERSION"
mkdir -p "${_zcompdump:h}"
compinit -d "$_zcompdump"
unset _zcompdump
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}' 'r:|[._-]=* r:|=*'
zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"
zstyle ':completion:*' use-cache on
zstyle ':completion:*' cache-path "${XDG_CACHE_HOME:-$HOME/.cache}/zsh/compcache"

# ── Key bindings (emacs mode, like bash) ─────────────────────────────────────
bindkey -e
bindkey '^[[1;5C' forward-word        # Ctrl+Right
bindkey '^[[1;5D' backward-word       # Ctrl+Left
bindkey '^[[H' beginning-of-line      # Home
bindkey '^[[F' end-of-line            # End
bindkey '^[[3~' delete-char           # Delete
bindkey '^H' backward-kill-word       # Ctrl+Backspace
bindkey -M menuselect '^[[Z' reverse-menu-complete  # Shift+Tab

# ── Tools ─────────────────────────────────────────────────────────────────────
(( ! $+commands[mise] )) || eval "$(mise activate zsh)"
(( ! $+commands[zoxide] )) || eval "$(zoxide init zsh)"
# fzf: Ctrl+T inserts files, Alt+C changes directory. atuin then takes Ctrl+R.
(( ! $+commands[fzf] )) || source <(fzf --zsh)
# atuin: Ctrl+R and Up search the shared history, as in your bash setup.
(( ! $+commands[atuin] )) || eval "$(atuin init zsh)"

# ── Aliases ───────────────────────────────────────────────────────────────────
[[ ! -r "${XDG_CONFIG_HOME:-$HOME/.config}/aliasrc" ]] || source "${XDG_CONFIG_HOME:-$HOME/.config}/aliasrc"

# ── Plugins ───────────────────────────────────────────────────────────────────
[[ ! -r /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh ]] ||
    source /usr/share/zsh/plugins/zsh-autosuggestions/zsh-autosuggestions.zsh

# ── Prompt ────────────────────────────────────────────────────────────────────
(( ! $+commands[starship] )) || eval "$(starship init zsh)"

# ── Greeting ──────────────────────────────────────────────────────────────────
# Responsive Fastfetch sized to the window; also defines ff, ff-full, ff-medium, ff-narrow, ff-minimal.
if [[ -o interactive && -r "${XDG_CONFIG_HOME:-$HOME/.config}/zsh/fastfetch.zsh" ]]; then
    source "${XDG_CONFIG_HOME:-$HOME/.config}/zsh/fastfetch.zsh"

    function clear { _ff_clear "$@" }
fi

# Syntax highlighting wraps ZLE widgets, so it loads after everything else.
[[ ! -r /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh ]] ||
    source /usr/share/zsh/plugins/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh

(( ! $+functions[_ff_start] )) || _ff_start
