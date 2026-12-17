#!/bin/bash
# Claude Code status line — minimal, Nerd Font icons (Hack Nerd Font), no emoji.
# Layout: model effort  dir branch  ctx  5h-limit  weekly-limit
input=$(cat)

eval "$(jq -r '
  @sh "model=\(.model.display_name // "?")",
  @sh "model_id=\(.model.id // "")",
  @sh "effort=\(.effort.level // "")",
  @sh "cwd=\(.workspace.current_dir // .cwd // "")",
  @sh "ctx_tok=\(
      if .context_window.current_usage then
        (.context_window.current_usage | (.input_tokens // 0) + (.cache_creation_input_tokens // 0) + (.cache_read_input_tokens // 0))
      else (.context_window.total_input_tokens // "") end)",
  @sh "s_pct=\(.rate_limits.five_hour.used_percentage // "")",
  @sh "s_reset=\(.rate_limits.five_hour.resets_at // "")",
  @sh "w_pct=\(.rate_limits.seven_day.used_percentage // "")",
  @sh "w_reset=\(.rate_limits.seven_day.resets_at // "")"
' <<<"$input")"

# ---- tweakables ----------------------------------------------------------
# Traffic-light thresholds: green below WARN, yellow from WARN, red from CRIT
CTX_WARN=100000      # context tokens
CTX_CRIT=150000      # context tokens (red also adds a warning icon)
LIM_WARN=75          # 5h / weekly limit %
LIM_CRIT=90          # 5h / weekly limit %

# Icons as UTF-8 byte escapes (Nerd Font private-use codepoints)
I_MODEL=$'\363\260\232\251'   # md-robot          U+F06A9
I_EFFORT=$'\363\260\223\205'  # md-speedometer    U+F04C5
I_DIR=$'\363\260\211\226'     # md-folder_outline U+F0256
I_BRANCH=$'\356\234\245'       # dev-git_branch    U+E725
I_CTX=$'\363\260\247\221'     # md-brain          U+F09D1
I_WARN=$'\357\201\261'         # fa-warning        U+F071
I_5H=$'\363\260\224\237'      # md-timer_sand     U+F051F
I_WEEK=$'\363\260\250\263'    # md-calendar_week  U+F0A33

# Rarity colors (WoW item quality), 24-bit
LEGENDARY=$'\033[38;2;255;128;0m'   # orange
EPIC=$'\033[38;2;163;53;238m'       # purple
RARE=$'\033[38;2;0;112;221m'        # blue
UNCOMMON=$'\033[38;2;30;255;0m'     # green
COMMON=$'\033[38;2;255;255;255m'    # white
POOR=$'\033[38;2;157;157;157m'      # grey

# Model rarity: family tier, one step down if not that family's latest release.
# Update LATEST_MODELS when new models ship.
LATEST_MODELS="claude-fable-5-2 claude-opus-5-5 claude-sonnet-5-5 claude-haiku-5-5"

WHT=$'\033[38;2;255;255;255m'; AMB=$'\033[38;2;255;175;0m'  # white, amber
MAIN_BRANCHES="main master"   # shown green; any other branch is amber
DIM=$'\033[2m'; GRN=$'\033[32m'; YEL=$'\033[33m'; RED=$'\033[31m'; BOLD=$'\033[1m'; R=$'\033[0m'
SEP="   "
# --------------------------------------------------------------------------

lim_color() { local p=${1%.*}; ((p >= LIM_CRIT)) && printf %s "$RED" && return
              ((p >= LIM_WARN)) && printf %s "$YEL" && return; printf %s "$GRN"; }

rarity() { # tier number -> color (4 legendary ... -1 poor)
  case $1 in 4) printf %s "$LEGENDARY";; 3) printf %s "$EPIC";; 2) printf %s "$RARE";;
              1) printf %s "$UNCOMMON";; 0) printf %s "$COMMON";; *) printf %s "$POOR";; esac
}

model_tier() { # model id -> tier
  local id=$1 tier latest
  case $id in
    *fable*)  tier=4 ;;
    *opus*)   tier=3 ;;
    *sonnet*) tier=2 ;;
    *haiku*)  tier=1 ;;
    *)        echo 0; return ;;
  esac
  for latest in $LATEST_MODELS; do
    [[ $id == "$latest"* ]] && { echo $tier; return; }
  done
  echo $((tier - 1))
}

effort_tier() { # effort level -> tier
  case $1 in max) echo 4;; xhigh) echo 3;; high) echo 2;; medium) echo 1;; low) echo 0;; *) echo -1;; esac
}

countdown() { # epoch -> 1h23m / 2d4h
  local s=$(( $1 - $(date +%s) )); ((s < 0)) && s=0
  local d=$((s/86400)) h=$((s%86400/3600)) m=$((s%3600/60))
  if ((d > 0)); then printf '%dd%dh' $d $h
  elif ((h > 0)); then printf '%dh%02dm' $h $m
  else printf '%dm' $m; fi
}

mt=$(model_tier "$model_id"); mc=$(rarity "$mt")
((mt >= 4)) && mc+="$BOLD"
out="${mc}${I_MODEL} ${model}${R}"
if [[ -n $effort ]]; then
  et=$(effort_tier "$effort"); ec=$(rarity "$et")
  ((et >= 4)) && ec+="$BOLD"
  out+=" ${ec}${I_EFFORT} ${effort}${R}"
fi

if [[ -n $cwd ]]; then
  out+="${SEP}${WHT}${I_DIR} ${cwd##*/}${R}"
  branch=$(git -C "$cwd" branch --show-current 2>/dev/null)
  if [[ -n $branch ]]; then
    bc=$AMB
    for b in $MAIN_BRANCHES; do [[ $branch == "$b" ]] && bc=$GRN; done
    out+=" ${bc}${I_BRANCH} ${branch}${R}"
  fi
fi

if [[ -n $ctx_tok && $ctx_tok != 0 ]]; then
  k=$(( (ctx_tok + 500) / 1000 ))k
  if   ((ctx_tok >= CTX_CRIT)); then out+="${SEP}${RED}${BOLD}${I_WARN} ${I_CTX} ${k}${R}"
  elif ((ctx_tok >= CTX_WARN)); then out+="${SEP}${YEL}${I_CTX} ${k}${R}"
  else out+="${SEP}${GRN}${I_CTX} ${k}${R}"; fi
fi

if [[ -n $s_pct ]]; then
  c=$(lim_color "$s_pct")
  out+="${SEP}${c}${I_5H} ${s_pct%.*}%${R}"
  [[ -n $s_reset ]] && out+=" ${DIM}$(countdown "$s_reset")${R}"
fi

if [[ -n $w_pct ]]; then
  c=$(lim_color "$w_pct")
  out+="${SEP}${c}${I_WEEK} ${w_pct%.*}%${R}"
  [[ -n $w_reset ]] && out+=" ${DIM}$(countdown "$w_reset")${R}"
fi

printf '%s' "$out"
