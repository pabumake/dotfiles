# Homebrew removal for retired tools on macOS. scripts/shared/sunset.sh
# sources this file and calls sunset_packages_<name> for each tool in its
# RETIRED list, after that tool's stale links. It provides note, confirm, run
# and die. Each function MUST be idempotent and respect --dry-run and --yes.

brew_available() { command -v brew >/dev/null 2>&1; }

formula_installed() {
  brew_available && brew list --formula "$1" >/dev/null 2>&1
}

cask_installed() {
  brew_available && brew list --cask "$1" >/dev/null 2>&1
}

sunset_packages_init() {
  if ! brew_available; then
    note "Homebrew is not on PATH; only stale symlinks will be removed."
  fi
}

# -------- retired: cliamp (music player, replaced by mole) --------

sunset_packages_cliamp() {
  local untap=1 installed_packages item
  if formula_installed cliamp; then
    note "Uninstall formula: cliamp"
    if confirm "Uninstall retired cliamp formula?"; then
      run env HOMEBREW_NO_AUTOREMOVE=1 brew uninstall --formula cliamp \
        || die "Could not uninstall cliamp"
    else
      note "Skipped."
    fi
  else
    note "cliamp formula is already absent."
  fi
  if brew_available && brew tap | /usr/bin/grep -Fxq bjarneo/cliamp; then
    installed_packages="$(brew list --full-name)" \
      || die "Could not inspect installed Homebrew packages"
    for item in ${installed_packages}; do
      case "${item}" in
        cliamp|bjarneo/cliamp/cliamp) ;; # Ignore the planned removal during dry runs.
        bjarneo/cliamp/*)
          note "Keeping bjarneo/cliamp because ${item} still uses it."
          untap=0
          break ;;
      esac
    done
    if [ "${untap}" -eq 1 ]; then
      run brew untap bjarneo/cliamp || die "Could not remove the retired cliamp tap"
    fi
  fi
}

# -------- retired: herdr (TUI, replaced by herdr-app) --------

sunset_packages_herdr() {
  if formula_installed herdr; then
    note "Uninstall formula: herdr"
    if confirm "Uninstall retired herdr formula?"; then
      run env HOMEBREW_NO_AUTOREMOVE=1 brew uninstall --formula herdr \
        || die "Could not uninstall herdr"
    else
      note "Skipped."
    fi
  else
    note "herdr formula is already absent."
  fi
}

# -------- retired: ghostty (replaced by Omarchy's default terminal) --------

sunset_packages_ghostty() {
  if cask_installed ghostty; then
    note "Uninstall cask: ghostty"
    if confirm "Uninstall retired ghostty cask?"; then
      run brew uninstall --cask ghostty || die "Could not uninstall ghostty"
    else
      note "Skipped."
    fi
  else
    note "ghostty cask is already absent."
  fi
}
