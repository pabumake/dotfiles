#!/bin/bash
# macOS entry point. The README publishes this path for one-command installs:
#   https://raw.githubusercontent.com/pabumake/dotfiles/main/setup/bootstrap.sh
# Keep it working. The bootstrap itself is setup/macos/bootstrap.sh.
set -u

MACOS_BOOTSTRAP_URL="https://raw.githubusercontent.com/pabumake/dotfiles/main/setup/macos/bootstrap.sh"

if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  setup_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
  if [ -f "${setup_dir}/macos/bootstrap.sh" ]; then
    exec /bin/bash "${setup_dir}/macos/bootstrap.sh" "$@"
  fi
fi

# Run without a checkout (for example through curl): fetch the macOS
# bootstrap, which clones the repository and continues from there.
bootstrap_file="$(mktemp "${TMPDIR:-/tmp}/pabu-dotfiles-bootstrap.XXXXXX")" || {
  printf 'ERROR: Could not create a temporary file.\n' >&2
  exit 1
}
trap 'rm -f "${bootstrap_file}"' EXIT
curl -fsSL "${MACOS_BOOTSTRAP_URL}" -o "${bootstrap_file}" || {
  printf 'ERROR: Could not download %s\n' "${MACOS_BOOTSTRAP_URL}" >&2
  exit 1
}
/bin/bash "${bootstrap_file}" "$@"
