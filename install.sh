#!/usr/bin/env bash
# Install the skills: each app (as a Flatpak, unless it is already installed any way), its
# `<app>-lite` command, and the skill for Claude Code and/or OpenCode. Safe to run again.
#
# Usage: ./install.sh [--claude] [--opencode] [--skip-app] [--force] [SKILL...]
#   SKILL       photocraft-lite, filmcraft-lite, lightcraft-lite, ... (default: all; see all_skills)
#   no --claude/--opencode: both
#   --skip-app  leave the apps alone (you install them yourself: see the README)
#   --force     replace a skill folder or command of the same name that this script didn't make
set -euo pipefail

repo="$(cd "$(dirname "$0")" && pwd)"
remote="artcraft-oci"
remote_url="https://getartcraft.com/artcraft-oci.flatpakrepo"
# skill  Flatpak app id  tool script
all_skills="photocraft-lite:ai.storyteller.photocraft:pc.py
filmcraft-lite:ai.storyteller.filmcraft:fc.py
lightcraft-lite:ai.storyteller.lightcraft:lc.py
effectcraft-lite:ai.storyteller.effectcraft:ec.py
anicraft-lite:ai.storyteller.anicraft:ac.py
soundcraft-lite:ai.storyteller.soundcraft:sc.py
texturecraft-lite:ai.storyteller.texturecraft:tc.py
materialcraft-lite:ai.storyteller.materialcraft:mc.py
vectorcraft-lite:ai.storyteller.vectorcraft:vc.py
designcraft-lite:ai.storyteller.designcraft:dc.py
figcraft-lite:ai.storyteller.figcraft:gc.py
pdfcraft-lite:ai.storyteller.pdfcraft:pf.py
wordcraft-lite:ai.storyteller.wordcraft:wc.py
deckcraft-lite:ai.storyteller.deckcraft:kc.py
gridcraft-lite:ai.storyteller.gridcraft:gr.py
cadcraft-lite:ai.storyteller.cadcraft:cd.py
craft-anything-lite:ai.storyteller.craft-anything:ca.py"

claude=false; opencode=false; skip_app=false; force=false; wanted=()
for arg in "$@"; do
  case "$arg" in
    --claude) claude=true ;;
    --opencode) opencode=true ;;
    --skip-app) skip_app=true ;;
    --force) force=true ;;
    -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "unknown option: $arg (see --help)" >&2; exit 2 ;;
    *) grep -q "^$arg:" <<<"$all_skills" || { echo "unknown skill: $arg (see --help)" >&2; exit 2; }
       wanted+=("$arg") ;;
  esac
done
if ! $claude && ! $opencode; then claude=true; opencode=true; fi
# a read loop, not mapfile: macOS's /bin/bash is 3.2, which has none (the 2026-12-03 review)
if [ ${#wanted[@]} -eq 0 ]; then
  while IFS= read -r s; do wanted+=("$s"); done < <(cut -d: -f1 <<<"$all_skills")
fi

# 1. ArtCraft's own signed Flatpak remote (per user, no sudo), only once an app is missing.
remote_ready=false
need_remote() {
  $remote_ready && return 0
  command -v flatpak >/dev/null || return 1  # macOS, or no flatpak: the app is skipped, the rest goes on
  if ! flatpak remotes --user --columns=name | grep -qx "$remote"; then
    flatpak remote-add --user --if-not-exists "$remote" "$remote_url" ||
      { echo "could not add the Flatpak remote $remote ($remote_url)" >&2; exit 1; }
    echo "added Flatpak remote $remote"
  fi
  remote_ready=true
}

place() {  # place SKILL_DIR DEST MODE(link|copy)
  local skill="$1" dest="$2" mode="$3"
  if [ -e "$dest" ] || [ -L "$dest" ]; then
    if [ -L "$dest" ] && [ "$(readlink -f "$dest")" = "$(readlink -f "$skill")" ]; then
      :                                   # our link
    elif [ -f "$dest/.installed-by-artcraft-skills-lite" ]; then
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
    echo "copied from $skill" > "$dest/.installed-by-artcraft-skills-lite"
  fi
  echo "skill: $dest"
}

mkdir -p "$HOME/.local/bin"
for name in "${wanted[@]}"; do
  IFS=: read -r _ app script < <(grep "^$name:" <<<"$all_skills")
  skill="$repo/$name"

  # 2. The app. The tools' own finder (shared/lite.py) says whether any install of it is here: a
  #    Flatpak for the user or the whole system (the old `flatpak info --user` missed a system one and
  #    installed a second copy), a package, a .tar.gz or an AppImage. Only a missing app gets the
  #    Flatpak (the owner, 2026-12-03: "i dont know why it wouldn't be supportive of more than one
  #    install method"). ARTCRAFT_LITE_INSTALL=native (or <APP>_LITE_INSTALL) means: never the Flatpak.
  if ! $skip_app; then
    short="${app#ai.storyteller.}"
    mode_var="$(tr 'a-z-' 'A-Z_' <<<"$short")_LITE_INSTALL"
    mode="${!mode_var:-${ARTCRAFT_LITE_INSTALL:-}}"
    #    find's exit: 0 installed with its CLI; 1 not installed; 3 installed without the CLI the tools
    #    run, 4 a setting is wrong: both said and skipped (neither "installed" nor a quiet second copy).
    rc=0; found="$(python3 "$repo/shared/lite.py" find "$short" 2>&1)" || rc=$?
    if [ "$rc" -eq 0 ]; then
      case "$found" in
        flatpak\ *) echo "$app is installed ($(flatpak info "$app" | awk '/Version:/{print $2}')); updates: flatpak update" ;;
        *) echo "$short is installed (${found#* }); not adding the Flatpak" ;;
      esac
    elif [ "$rc" -ne 1 ] || [ "$mode" = native ]; then
      echo "skip $short: ${found#error: }" >&2
    elif need_remote; then
      flatpak install --user --noninteractive -y "$remote" "$app"
    else
      echo "skip $short: it isn't installed, and flatpak isn't here to install it (pacman -S flatpak), or" \
           "install a release from https://github.com/storytold/$short/releases yourself (see the README)" >&2
    fi
  fi

  # 3. The command, a link into this clone (a git pull updates it). Only our own link (into this
  #    clone, or an older clone's $name/scripts/$script) is replaced, unless --force. The scripts are
  #    executable in git (100755); chmod only a copy that lost the bit, so the clone stays clean.
  [ -x "$skill/scripts/$script" ] || chmod +x "$skill/scripts/$script"
  cmd="$HOME/.local/bin/$name"
  if { [ -e "$cmd" ] || [ -L "$cmd" ]; } && ! $force && \
     ! { [ -L "$cmd" ] && case "$(readlink "$cmd")" in */"$name/scripts/$script") true ;; *) false ;; esac; }; then
    echo "skip $cmd: something else is there (use --force to replace it)" >&2
  else
    # a folder in the way (only replaced with --force): ln would put the link inside it
    if [ -d "$cmd" ] && [ ! -L "$cmd" ]; then rm -rf -- "$cmd"; fi
    # rm, then ln -sfn: BSD ln (macOS) has no -T; the folder case is handled above
    rm -f -- "$cmd"
    if ln -sfn "$skill/scripts/$script" "$cmd"; then
      echo "command: $cmd"
    else
      echo "skip $cmd: could not link it there" >&2
    fi
  fi

  # 4. The skill. Claude Code: a link into this clone. OpenCode: a copy (its scan of linked
  #    skill folders isn't verified), refreshed by running this script again after a pull.
  $claude && place "$skill" "$HOME/.claude/skills/$name" link
  $opencode && place "$skill" "$HOME/.config/opencode/skills/$name" copy
done

case ":$PATH:" in
  *":$HOME/.local/bin:"*) ;;
  *) echo "note: $HOME/.local/bin is not on your PATH; add it to your shell profile" ;;
esac
echo "done. Start a new agent session to pick the skills up."
