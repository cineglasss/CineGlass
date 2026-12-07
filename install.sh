#!/usr/bin/env bash
set -Eeuo pipefail
HOME_APP="${CINEGLASS_HOME:-${XDG_DATA_HOME:-$HOME/.local/share}/cineglass}"; APP="$HOME_APP/app"; VENV="$HOME_APP/app-venv"; BOX="$HOME_APP/vendor/Moviebox-API"; BOX_VENV="$HOME_APP/moviebox-venv"; BINDIR="${CINEGLASS_BIN_DIR:-$HOME/.local/bin}"
COMMIT="d840d5d32f9e5c24cb13eacd318f946f84e4756b"; REPO="${1:-${CINEGLASS_REPO_URL:-}}"
say(){ printf '[CineGlass] %s\n' "$*"; }; die(){ printf '[CineGlass] خطأ: %s\n' "$*" >&2; exit 1; }
command -v git >/dev/null || die "git غير مثبت"; command -v python3 >/dev/null || die "python3 غير مثبت"
python3 - <<'PY' || exit 1
import sys,venv
if sys.version_info<(3,10): raise SystemExit("يتطلب Python 3.10+")
PY
mkdir -p "$HOME_APP/vendor" "$HOME_APP/logs" "$BINDIR"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd || true)"
if [[ -f "$SRC/pyproject.toml" && -f "$SRC/cineglass/app.py" ]]; then
 if [[ "$SRC" != "$APP" ]]; then [[ ! -e "$APP" ]] || die "$APP موجود؛ لن أحذف ملفاته"; cp -R "$SRC" "$APP"; else APP="$SRC"; fi
elif [[ -n "$REPO" ]]; then
 if [[ -d "$APP/.git" ]]; then git -C "$APP" pull --ff-only || die "تعذر تحديث النسخة دون دمج"; elif [[ -e "$APP" ]]; then die "$APP موجود وليس Git"; else git clone --depth 1 "$REPO" "$APP"; fi
else die "حدّد المستودع: https://github.com/cineglasss/CineGlass.git"; fi
[[ -f "$APP/pyproject.toml" ]] || die "لم أعثر على pyproject.toml"
python3 -m venv "$VENV"; "$VENV/bin/python" -m pip install --upgrade pip; "$VENV/bin/python" -m pip install "$APP"
if [[ -d "$BOX/.git" ]]; then [[ "$(git -C "$BOX" rev-parse HEAD)" == "$COMMIT" ]] || die "نسخة Moviebox مختلفة في $BOX؛ انقلها يدوياً"; elif [[ -e "$BOX" ]]; then die "$BOX موجود وليس مستودع Git"; else git clone https://github.com/walterwhite-69/Moviebox-API.git "$BOX"; git -C "$BOX" checkout --detach "$COMMIT"; fi
python3 -m venv "$BOX_VENV"; "$BOX_VENV/bin/python" -m pip install --upgrade pip; "$BOX_VENV/bin/python" -m pip install -r "$BOX/requirements.txt"
cat > "$BINDIR/cineglass" <<EOF
#!/usr/bin/env bash
set -Eeuo pipefail
export CINEGLASS_HOME="\${CINEGLASS_HOME:-$HOME_APP}"
export CINEGLASS_MOVIEBOX_DIR="\${CINEGLASS_MOVIEBOX_DIR:-$BOX}"
export CINEGLASS_MOVIEBOX_PYTHON="\${CINEGLASS_MOVIEBOX_PYTHON:-$BOX_VENV/bin/python}"
exec "$VENV/bin/python" -m cineglass.runner "\$@"
EOF
chmod 755 "$BINDIR/cineglass"; say "انتهى التثبيت. شغّل $BINDIR/cineglass"; [[ ":$PATH:" == *":$BINDIR:"* ]] || say "أضف $BINDIR إلى PATH"; say "التطبيق 0.0.0.0:8000 ومحرك Moviebox محلي 127.0.0.1:8001"
