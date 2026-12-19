#### Pure Zsh Only Configuration

# zprof#1
# zmodload zsh/zprof

[ -f "$HOME/.profile.chin" ] && source $HOME/.profile.chin

export CHIN_PRIVATE_DIR=$CHIN_FILES_DIR/private
export CHIN_PRIVATE_ENV=$CHIN_PRIVATE_DIR/private-envs

export CHIN_CACHE_DIR="${XDG_CACHE_HOME:-$HOME/.cache}"
export CHIN_CONFIG_DIR="${CHIN_CONFIG_DIR:-${CHIN_FILES_DIR}/config}"
export CHIN_ZSH_CACHE_DIR="${CHIN_CACHE_DIR}/zsh"

autoload -U add-zsh-hook

########################################
### Editor
########################################
# Finally, make sure the terminal is in application mode, when zle is
# active. Only then are the values from $terminfo valid.
if (( ${+terminfo[smkx]} )) && (( ${+terminfo[rmkx]} )); then
    function zle-line-init () {
        echoti smkx
    }
    function zle-line-finish () {
        echoti rmkx
    }
    zle -N zle-line-init
    zle -N zle-line-finish
fi


bindkey -e # use Emacs keybindings

[[ -n "${terminfo[kend]}" ]] && bindkey -- "${terminfo[kend]}" end-of-line
[[ -n "${terminfo[khome]}" ]] && bindkey -- "${terminfo[khome]}" beginning-of-line

WORDCHARS='*?_-[]~&;!#$%^(){}<>|'

setopt INTERACTIVE_COMMENTS

# Quote Windows paths so zsh does not eat backslashes: C:\foo -> 'C:\foo'
chin-quote-pasted-windows() {
    emulate -L zsh -o extendedglob
    local p=$1
    p=${p//$'\r'}
    local orig=$p
    local t=${${p##[[:space:]]#}%%[[:space:]]#}

    REPLY=$p
    [[ -n $t ]] || return 0

    local inner=$t
    if [[ $inner == \"*\" ]]; then
        inner=${inner[2,-2]}
    elif [[ $inner == \'*\' ]]; then
        return 0
    fi

    if [[ $inner != *$'\n'* && ( $inner == [A-Za-z]:[\\/]* || $inner == \\\\* ) ]]; then
        if [[ $inner == *\\* || $inner == *[[:space:]]* ]]; then
            REPLY=${(q-)inner}
            return 0
        fi
    fi

    if [[ $orig != *[\'\"]* ]]; then
        local -a match mbegin mend
        REPLY=${orig//(#b)([A-Za-z]:\\[^[:space:]\'\"<>\|\;\&\(\)]##|\\\\[^[:space:]\'\"<>\|\;\&\(\)]##)/${(q-)match[1]}}
    fi
}

chin-bracketed-paste() {
    local content
    local start=$#LBUFFER
    zle .bracketed-paste -N content

    chin-quote-pasted-windows "$content"
    content=$REPLY

    local -a schema
    zstyle -a :bracketed-paste-url-magic schema schema || schema=(http:// https:// ftp:// ftps:// file:// ssh:// sftp:// magnet:)
    local wantquote=${NUMERIC:-0}
    if (( wantquote == 0 )) && [[ $content = (${(~j:|:)schema})* ]]; then
        wantquote=1
    fi
    if (( wantquote == 1 )); then
        content=${(q-)content}
    fi

    LBUFFER+=$content
    YANK_START=$start
    YANK_END=$#LBUFFER
    zle -f yank
}

autoload -Uz url-quote-magic
zle -N self-insert url-quote-magic
zle -N bracketed-paste chin-bracketed-paste

autoload -Uz edit-command-line
zle -N edit-command-line
bindkey '^X^E' edit-command-line

########################################
### Completion
########################################
# https://gist.github.com/ctechols/ca1035271ad134841284
autoload -Uz compinit
ZSH_COMPDUMP="$CHIN_ZSH_CACHE_DIR/zcompdump"

# Defer the expensive first compinit until completion is actually requested.
typeset -g _CHIN_COMPLETION_INITIALIZED=0

_chin_initialize_completion() {
    (( _CHIN_COMPLETION_INITIALIZED )) && return 0

    setopt localoptions extendedglob nullglob
    # http://zsh.sourceforge.net/Doc/Release/Expansion.html#Glob-Qualifiers
    # http://zsh.sourceforge.net/Doc/Release/Conditional-Expressions.html#Conditional-Expressions
    if [[ ! -e "${ZSH_COMPDUMP}" || -n ${~"${ZSH_COMPDUMP}"}(#qmh+24) ]]; then
        rm -f "$ZSH_COMPDUMP"
        compinit -d "$ZSH_COMPDUMP"
    else
        # Keep security checks for missing/stale dumps; -C is only for fresh caches.
        compinit -C -d "$ZSH_COMPDUMP"
    fi

    _CHIN_COMPLETION_INITIALIZED=1
}

chin-init-completion() {
    _chin_initialize_completion
}

_chin_lazy_completion() {
    local widget="$WIDGET"
    _chin_initialize_completion || return
    # compinit replaces this placeholder with the real completion widget.
    zle "$widget"
}

if [[ -o zle ]]; then
    for _chin_completion_widget in \
        complete-word \
        delete-char-or-list \
        expand-or-complete \
        expand-or-complete-prefix \
        list-choices \
        menu-complete \
        menu-expand-or-complete; do
        zle -N "$_chin_completion_widget" _chin_lazy_completion
    done
    unset _chin_completion_widget
fi


## Autocompletion with an arrow-key driven interface
zstyle ':completion:*' menu select

## Case insensitive
zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}' 'r:|[._-]=* r:|=* l:|=*'

zstyle ':completion:*' use-cache on
zstyle ':completion:*' cache-path "$CHIN_ZSH_CACHE_DIR/zcompcache"

## For autocompletion of command line switches for aliases
setopt COMPLETE_ALIASES
setopt MAGIC_EQUAL_SUBST
setopt COMPLETE_IN_WORD

## COMMAND HISTORY
HISTFILE="$CHIN_ZSH_CACHE_DIR/cmd-hist"
# Keep HISTSIZE larger than SAVEHIST so duplicate-first expiry has room to work.
HISTSIZE=120000
SAVEHIST=100000

HISTORY_IGNORE='(ls|ll|lla|j|jl|ptt|wtt|hpx|clear|fgt)( *|)'

setopt EXTENDED_HISTORY
setopt HIST_EXPIRE_DUPS_FIRST
setopt HIST_FCNTL_LOCK
setopt HIST_IGNORE_DUPS
setopt HIST_IGNORE_SPACE
setopt HIST_SAVE_NO_DUPS
setopt HIST_VERIFY
setopt SHAREHISTORY      #Share and incrementally append history across terminals


autoload -Uz up-line-or-beginning-search down-line-or-beginning-search
zle -N up-line-or-beginning-search
zle -N down-line-or-beginning-search

[[ -n "${terminfo[kcuu1]}" ]] && bindkey -- "${terminfo[kcuu1]}" up-line-or-beginning-search
[[ -n "${terminfo[kcud1]}" ]] && bindkey -- "${terminfo[kcud1]}" down-line-or-beginning-search


## DIRECTORY NAVI
export DIR_HISTFILE="$CHIN_ZSH_CACHE_DIR/dir-hist"

function chin-chpwd-append-dir() {
    [ -n  "$HISTFILE" ] && echo "$PWD" >> "$DIR_HISTFILE"
}
add-zsh-hook -Uz chpwd chin-chpwd-append-dir
chin-chpwd-append-dir

function chin-clear-history-file {
    perl -i.bak -lne 'print if !$seen{$_}++ && -d $_' "$DIR_HISTFILE"
}

function osc7 {
    local LC_ALL=C
    export LC_ALL

    setopt localoptions extendedglob
    input=( ${(s::)PWD} )
    uri=${(j::)input/(#b)([^A-Za-z0-9_.\!~*\'\(\)-\/])/%${(l:2::0:)$(([##16]#match))}}
    print -n "\e]7;file://${HOSTNAME}${uri}\e\\"
}
add-zsh-hook -Uz chpwd osc7

########################################
### Frame
########################################
fpath=("$CHIN_CONFIG_DIR/zsh/functions" "$fpath[@]")
autoload -Uz promptinit
promptinit
prompt chin

## To list all available prompt themes by: prompt -l
# if [ -f "$ZSH_CONFIG_DIR/functions/prompt_chin_setup" ]; then
# else
#    export PROMPT="%(?..%F{red}[%?]%f )%(1j.%F{cyan}(%j)%f .)%B%F{yellow}%n%f%b at %B%F{blue}%m%f%b in %B%F{green}%~%f%b${prompt_newline}> "
# fi

# Clear Buffer
function chin-clear-scrollback-buffer {
    clear
    # clear buffer. The following sequence code is available for xterm.
    printf '\e[3J'
    # .reset-prompt: bypass the zsh-syntax-highlighting wrapper
    # https://github.com/sorin-ionescu/prezto/issues/1026
    # https://github.com/zsh-users/zsh-autosuggestions/issues/107#issuecomment-183824034
    # -R: redisplay the prompt to avoid old prompts being eaten up
    # https://github.com/Powerlevel9k/powerlevel9k/pull/1176#discussion_r299303453
    zle .reset-prompt && zle -R
}
zle -N chin-clear-scrollback-buffer
bindkey '^L' chin-clear-scrollback-buffer



########################################
### Title
########################################
function xterm_title_precmd () {
    print -Pn -- '\e]2;%n@%m %~\a'
    [[ "$TERM" == 'screen'* ]] && print -Pn -- '\e_\005{g}%n\005{-}@\005{m}%m\005{-} \005{B}%~\005{-}\e\\'
}

function xterm_title_preexec () {
    print -Pn -- '\e]2;%n@%m %~ %# ' && print -n -- "${(q)1}\a"
    [[ "$TERM" == 'screen'* ]] && { print -Pn -- '\e_\005{g}%n\005{-}@\005{m}%m\005{-} \005{B}%~\005{-} %# ' && print -n -- "${(q)1}\e\\"; }
}

if [[ "$TERM" == (foot*|alacritty|screen*|xterm*|tmux*|putty*|konsole*|gnome*) ]]; then
    add-zsh-hook -Uz precmd xterm_title_precmd
    add-zsh-hook -Uz preexec xterm_title_preexec
fi


### PATH Settings
export PATH="$CHIN_CONFIG_DIR/scripts:$PATH"
[ -d "$CHIN_PRIVATE_DIR/config/bin" ] && export PATH="$CHIN_PRIVATE_DIR/config/bin:$PATH"

# zprof#2
# zprof
