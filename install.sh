#!/usr/bin/env bash
# Install photocraft-lite: the PhotoCraft Flatpak, the `photocraft-lite` command, and the
# skill for Claude Code and/or OpenCode. Safe to run again: it refreshes what it installed.
#
# Usage: ./install.sh [--claude] [--opencode] [--skip-app] [--force]
#   no --claude/--opencode: both
#   --skip-app  don't touch Flatpak (the app is already installed)
#   --force     replace a skill folder of the same name that this script didn't make
set -euo pipefail

repo="$(cd "$(dirname "$0")" && pwd)"
skill="$repo/photocraft-lite"
app="ai.storyteller.photocraft"
remote="artcraft-oci"
remote_url="https://getartcraft.com/artcraft-oci.flatpakrepo"

claude=false; opencode=false; skip_app=false; force=false
for arg in "$@"; do
  case "$arg" in
    --claude) claude=true ;;
    --opencode) opencode=true ;;
    --skip-app) skip_app=true ;;
    --force) force=true ;;
    -h|--help) sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
  esac
done
if ! $claude && ! $opencode; then claude=true; opencode=true; fi

# 1. The app, from ArtCraft's own signed Flatpak remote (per user, no sudo).
if ! $skip_app; then
  command -v flatpak >/dev/null || { echo "flatpak is not installed (pacman -S flatpak)" >&2; exit 1; }
  if ! flatpak remotes --user --columns=name | grep -qx "$remote"; then
    flatpak remote-add --user --if-not-exists "$remote" "$remote_url"
    echo "added Flatpak remote $remote"
  fi
  if flatpak info --user "$app" >/dev/null 2>&1; then
    echo "PhotoCraft is installed ($(flatpak info --user "$app" | awk '/Version:/{print $2}')); updates: flatpak update"
  else
    flatpak install --user --noninteractive -y "$remote" "$app"
  fi
fi

# 2. The command, a link into this clone (a git pull updates it).
mkdir -p "$HOME/.local/bin"
chmod 755 "$skill/scripts/pc.py"
ln -sfn "$skill/scripts/pc.py" "$HOME/.local/bin/photocraft-lite"
echo "command: $HOME/.local/bin/photocraft-lite"
case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) echo "note: $HOME/.local/bin is not on your PATH; add it to your shell profile" ;;
esac

# 3. The skill. Claude Code: a link into this clone. OpenCode: a copy (its scan of linked
#    skill folders isn't verified), refreshed by running this script again after a pull.
place() {  # place DEST MODE(link|copy)
  local dest="$1" mode="$2"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    if [ -L "$dest" ] && [ "$(readlink -f "$dest")" = "$(readlink -f "$skill")" ]; then
      :                                   # our link
    elif [ -f "$dest/.installed-by-better-artcraft-skills" ]; then
      :                                   # our copy
    elif ! $force; then
      echo "skip $dest: something else is there (use --force to replace it)" >&2
      return 0
    fi
    rm -rf -- "$dest"
  fi
  mkdir -p "$(dirname "$dest")"
  if [ "$mode" = link ]; then
    ln -s "$skill" "$dest"
  else
    mkdir -p "$dest"
    (cd "$skill" && tar -cf - --exclude='__pycache__' .) | tar -xf - -C "$dest"
    echo "copied from $skill" > "$dest/.installed-by-better-artcraft-skills"
  fi
  echo "skill: $dest"
}
$claude && place "$HOME/.claude/skills/photocraft-lite" link
$opencode && place "$HOME/.config/opencode/skills/photocraft-lite" copy
echo "done. Start a new agent session to pick the skill up."
