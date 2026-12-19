#!/usr/bin/env bash
# tools/aur-publish.sh – put the released version on the AUR. Run on Arch, after tools/release.sh.
# Copies packaging/aur/* into your AUR clone, fills the checksums, BUILDS + TESTS the package (makepkg, runs
# tests/run.sh inside), writes .SRCINFO, commits and – after you say y – pushes.
# Needs once: an AUR account with your SSH public key (aur.archlinux.org → My Account), packages base-devel + pacman-contrib.
# Same version again with only packaging changes: raise pkgrel in packaging/aur/PKGBUILD first.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"

# ╔══════════════════════════════════════════════════════════════════╗
# ║  CHANGE HERE – nothing else in this file                         ║
# ╚══════════════════════════════════════════════════════════════════╝
AUR_URL="ssh://aur@aur.archlinux.org/mazewalker.git"   # a new name: the first push creates the package
AUR_DIR="${AUR_DIR:-$HOME/.cache/mazewalker-aur}"      # your AUR clone (only PKGBUILD, .install, .SRCINFO)
# ════════════════════════════════════════════════════════════════════

no() { echo "✗ $*"; exit 1; }
command -v makepkg >/dev/null || no "needs Arch (makepkg)"
command -v updpkgsums >/dev/null || no "needs pacman-contrib (updpkgsums): sudo pacman -S pacman-contrib"
ver="$(sed -n 's/^pkgver=//p' "$repo/packaging/aur/PKGBUILD")"
git -C "$repo" ls-remote --exit-code --tags origin "v$ver" >/dev/null 2>&1 || no "tag v$ver not on GitHub – run tools/release.sh first"

[ -d "$AUR_DIR/.git" ] || git clone "$AUR_URL" "$AUR_DIR"
git -C "$AUR_DIR" pull -q --ff-only 2>/dev/null || true          # empty new package: nothing to pull
cp "$repo/packaging/aur/PKGBUILD" "$repo/packaging/aur/mazewalker.install" "$AUR_DIR/"
cd "$AUR_DIR"
echo "== checksums";  updpkgsums
echo "== build + test (makepkg, may ask your password for missing build packages)"
makepkg -f --syncdeps --cleanbuild
makepkg --printsrcinfo > .SRCINFO
git add PKGBUILD mazewalker.install .SRCINFO
if git diff --cached --quiet; then echo "✓ nothing new to publish"; exit 0; fi
git commit -q -m "mazewalker $ver"
echo "✓ built and tested: $(ls -1 mazewalker-"$ver"-*.pkg.tar.* | head -1)"
echo "   install it here now:  sudo pacman -U $AUR_DIR/$(ls -1 mazewalker-"$ver"-*.pkg.tar.* | head -1)"
read -r -p "Push mazewalker $ver to the AUR now? [y/N] " a
[ "$a" = "y" ] && git push -q origin HEAD:master && echo "✓ on the AUR: yay -S mazewalker" || echo "not pushed (commit is ready in $AUR_DIR)"
