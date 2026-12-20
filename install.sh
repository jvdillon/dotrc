#!/bin/bash

# Note: ubuntu defaults are:
# /etc/skel/{.bash_logout,.bashrc,.profile}

RCDIR="$PWD"

# Relative-symlink src -> dst, creating parent dirs. Never overwrite: if dst
# already exists (as a real file/dir, or a symlink to some other target) it is
# left untouched and the reason is reported. A symlink that already resolves
# to src but in the other (absolute/relative) form is rewritten.
# Optional 3rd arg = mode to chmod onto a freshly created link's target.
safelink() {
    local src="$1" dst="$2" mode="$3"
    mkdir -p "$(dirname "$dst")"
    # Relative only when both ends live under $HOME (survives moving $HOME);
    # otherwise ../ chains through / are brittle, so stay absolute.
    local rel="$src"
    case "$src/" in "$HOME"/*) case "$dst" in "$HOME"/*)
        rel="$(realpath -s --relative-to="$(dirname "$dst")" "$src")" ;;
    esac ;; esac
    if [ -L "$dst" ]; then
        local cur; cur="$(readlink "$dst")"
        if [ "$cur" = "$rel" ]; then
            echo "ok   (already linked):            $dst"
        elif [ "$(readlink -f "$dst")" = "$(readlink -f "$src")" ]; then
            ln -sfn "$rel" "$dst"
            echo "relink (same target, new form):   $dst -> $rel"
        else
            echo "skip (symlink -> other target):   $dst -> $cur  (wanted $rel)"
        fi
        return
    fi
    if [ -e "$dst" ]; then
        echo "skip (exists as real file/dir):   $dst"
        return
    fi
    ln -s "$rel" "$dst"
    [ -n "$mode" ] && chmod "$mode" "$dst"
    echo "link (created):                   $dst -> $rel"
}

# Home-directory dotfiles.
for f in ".profile" ".bash_aliases" ".bashrc" ".gitconfig" ".inputrc" ".pystartup" ".screenrc" ".tmux.conf" ".vimrc" ; do
    safelink "$RCDIR/$f" "$HOME/$f"
done

# Each .vim runtime file individually (not the whole dir) so vim/plugins can
# drop files into ~/.vim without polluting this repo, and vice-versa.
while IFS= read -r f; do
    safelink "$RCDIR/.vim/$f" "$HOME/.vim/$f"
done < <(cd "$RCDIR/.vim" && find . -type f | sed 's|^\./||')

safelink "$RCDIR/nvim_init.vim"           "$HOME/.config/nvim/init.vim"
safelink "$RCDIR/bc"                       "$HOME/.local/bin/bc"                     0744
safelink "$RCDIR/uvr"                      "$HOME/.local/bin/uvr"                    0744
# `git ais` shells out to this by bare name, so it must be on PATH.
safelink "$RCDIR/ai-change-description.sh" "$HOME/.local/bin/ai-change-description.sh" 0755

# In root:
# for p in ".profile" ".bash_aliases" ".bashrc" ".gitconfig" ".inputrc" ".pystartup" ".screenrc" ".tmux.conf" ".vimrc" ".config/nvim/init.vim" ".local/bin/bc" ".local/bin/uvr" ".local/bin/ai-change-description.sh"; do
#     [ -f "$p" ] && [ ! -L "$p" ] && [ ! -f "$p.bak" ] && mv $p $p.bak
#     ln -sf $(eval echo ~$SUDO_USER)/$p $(dirname $p)
# done
