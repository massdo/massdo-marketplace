# Launcher of the plugin's hooks: runs each hook on the plugin's own Node, never on the PATH's, and puts that Node in
# the home folder, at the version and SHA-256 that Thoth gives (ADR 0094). Run by /bin/sh, as the plugin's zip keeps
# no execute bit: node.sh run|guard <script>, or node.sh install, the installation run in the background, which the
# first call to Thoth of each session starts.
set -u

# The tools are looked up on the PATH, the system folders last: the tests put their stand-ins first.
PATH="${PATH:+$PATH:}/usr/bin:/bin:/usr/sbin:/sbin"
export PATH

thoth_self=$0
thoth_hooks=${0%/*}
thoth_home="$HOME/.local/share/thoth"
thoth_node="$thoth_home/node/bin/node"
thoth_status="$thoth_home/node.status"
thoth_lock="$thoth_home/node.lock"
thoth_tmp=""

# Reads and drops the hook's input, so that Claude Code's write never fails.
drain() {
  cat >/dev/null 2>&1 || :
}

# Writes the state of the installation, one line: its code and its detail.
say() {
  mkdir -p "$thoth_home" && printf '%s\n' "$*" >"$thoth_status.$$" && mv -f "$thoth_status.$$" "$thoth_status"
}

# True while a living installer holds the lock; a lock still without its PID counts for one minute.
installing() {
  [ -d "$thoth_lock" ] || return 1
  thoth_pid=$(cat "$thoth_lock/pid" 2>/dev/null) || thoth_pid=""
  case "$thoth_pid" in
    "") [ -z "$(find "$thoth_lock" -prune -mmin +1 2>/dev/null)" ] ;;
    *[!0-9]*) return 1 ;;
    *) kill -0 "$thoth_pid" 2>/dev/null ;;
  esac
}

# Takes the lock of the installation, or the one that a dead installer left; false when a living one holds it.
take_lock() {
  mkdir -p "$thoth_home" || return 1
  if ! mkdir "$thoth_lock" 2>/dev/null; then
    installing && return 1
    rm -rf "$thoth_lock"
    mkdir "$thoth_lock" 2>/dev/null || return 1
  fi
  printf '%s\n' "$$" >"$thoth_lock/pid"
}

# Starts the installation in the background, detached, its output closed, unless one is already running.
launch_install() {
  installing && return 0
  nohup /bin/sh "$thoth_self" install </dev/null >/dev/null 2>&1 &
}

# True when the archive is there with the SHA-256 that Thoth gave.
archive_checked() {
  [ -f "$thoth_part" ] || return 1
  if command -v shasum >/dev/null 2>&1; then
    printf '%s  %s\n' "$thoth_sha" "$thoth_part" | shasum -a 256 -c - >/dev/null 2>&1
  else
    printf '%s  %s\n' "$thoth_sha" "$thoth_part" | sha256sum -c - >/dev/null 2>&1
  fi
}

# Reads serverUrl / server_url from a JSON config file, using plain POSIX tools.
config_server_url() {
  for thoth_cfg in "${PLUGIN_DATA:+$PLUGIN_DATA/config.json}" "$thoth_home/config.json"; do
    [ -n "$thoth_cfg" ] && [ -f "$thoth_cfg" ] || continue
    thoth_found=$(sed -n 's/.*"server[Uu]rl"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p; s/.*"server_url"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$thoth_cfg" 2>/dev/null | head -n 1)
    if [ -n "$thoth_found" ]; then
      printf '%s\n' "$thoth_found"
      return 0
    fi
  done
  return 1
}

# True when running under Antigravity (PLUGIN_ROOT set without CLAUDE_PLUGIN_ROOT).
is_antigravity() {
  [ -n "${PLUGIN_ROOT:-}" ] && [ -z "${CLAUDE_PLUGIN_ROOT:-}" ]
}

# Emits a PreToolUse denial in the host's contract: protojson + exit 0 for Antigravity (which fails open on non-zero),
# stderr + exit 2 for Claude Code.
deny_guard() {
  thoth_reason=$1
  if is_antigravity; then
    thoth_escaped=$(printf '%s' "$thoth_reason" | sed 's/\\/\\\\/g; s/"/\\"/g' | tr '\n' ' ')
    printf '{"decision":"deny","reason":"%s"}\n' "$thoth_escaped"
    exit 0
  fi
  printf '%s\n' "$thoth_reason" >&2
  exit 2
}

# The installation: reads from Thoth the version and the SHA-256 of Node for this computer, keeps the Node already put
# when it has that version, otherwise downloads the official archive from nodejs.org, resuming where a download was
# cut, and puts its node only when the SHA-256 is right. A failure leaves the Node already there and writes its cause.
install_node() {
  umask 077
  take_lock || exit 0
  trap 'rm -rf "$thoth_lock" ${thoth_tmp:+"$thoth_tmp"}' EXIT
  thoth_os=$(uname -s 2>/dev/null) || thoth_os=""
  thoth_cpu=$(uname -m 2>/dev/null) || thoth_cpu=""
  case "$thoth_os $thoth_cpu" in
    "Darwin arm64") thoth_platform=darwin-arm64 ;;
    "Darwin x86_64") thoth_platform=darwin-x64 ;;
    *)
      say "unsupported $thoth_os $thoth_cpu"
      exit 0
      ;;
  esac
  thoth_url=${CLAUDE_PLUGIN_OPTION_SERVER_URL:-${THOTH_SERVER_URL:-}}
  if [ -z "$thoth_url" ]; then
    thoth_url=$(config_server_url) || thoth_url=""
  fi
  while [ "${thoth_url%/}" != "$thoth_url" ]; do thoth_url=${thoth_url%/}; done
  if [ -z "$thoth_url" ]; then
    say server
    exit 0
  fi
  thoth_given=$(curl -fsS --connect-timeout 10 --max-time 30 "$thoth_url/plugin/node?platform=$thoth_platform" 2>/dev/null) || thoth_given=""
  set -f
  # shellcheck disable=SC2086
  set -- $thoth_given
  set +f
  thoth_version=${1:-}
  thoth_sha=${2:-}
  if [ "$#" -ne 2 ] ||
    ! printf '%s\n' "$thoth_version" | grep -Eq '^[0-9]+\.[0-9]+\.[0-9]+$' ||
    ! printf '%s\n' "$thoth_sha" | grep -Eq '^[0-9a-f]{64}$'; then
    say server
    exit 0
  fi
  if [ -x "$thoth_node" ] && [ "$("$thoth_node" --version 2>/dev/null)" = "v$thoth_version" ]; then
    rm -f "$thoth_status"
    exit 0
  fi
  thoth_package="node-v$thoth_version-$thoth_platform"
  thoth_part="$thoth_home/$thoth_package.tar.xz.part"
  thoth_try=0
  until archive_checked; do
    thoth_try=$((thoth_try + 1))
    if [ "$thoth_try" -gt 6 ]; then
      say "download $thoth_curl"
      exit 0
    fi
    say downloading
    thoth_curl=0
    curl --proto '=https' --proto-redir '=https' --tlsv1.2 -fsSL -C - --connect-timeout 20 --speed-limit 1024 \
      --speed-time 60 -o "$thoth_part" "https://nodejs.org/dist/v$thoth_version/$thoth_package.tar.xz" \
      2>/dev/null || thoth_curl=$?
    case "$thoth_curl" in
      0)
        if ! archive_checked; then
          rm -f "$thoth_part"
          say checksum
          exit 0
        fi
        ;;
      22 | 33) archive_checked || rm -f "$thoth_part" ;;
    esac
  done
  thoth_tmp=$(mktemp -d "$thoth_home/.node-XXXXXXXX") || {
    say extract
    exit 0
  }
  if tar -xf "$thoth_part" -C "$thoth_tmp" "$thoth_package/bin/node" 2>/dev/null &&
    [ "$("$thoth_tmp/$thoth_package/bin/node" --version 2>/dev/null)" = "v$thoth_version" ] &&
    mkdir -p "${thoth_node%/*}" && mv -f "$thoth_tmp/$thoth_package/bin/node" "$thoth_node"; then
    rm -f "$thoth_part" "$thoth_status"
  else
    rm -f "$thoth_part"
    say extract
  fi
}

# What Claude tells the user when a call to Thoth is refused for want of the plugin's Node, from the installation's
# state.
refusal() {
  thoth_code=""
  thoth_detail=""
  if installing; then
    thoth_code=downloading
  elif [ -f "$thoth_status" ]; then
    read -r thoth_code thoth_detail <"$thoth_status" || :
  fi
  thoth_self_help="N'installe pas Node toi-même : le plugin s'en charge."
  case "$thoth_code" in
    server)
      echo "Thoth : le plugin n'a pas pu lire auprès du serveur Thoth la version de Node à poser : le serveur est injoignable, ou l'adresse du serveur manque dans le plugin. Dis à l'utilisateur de vérifier sa connexion à Internet et l'adresse du serveur, puis rappelle le même outil. $thoth_self_help"
      ;;
    download)
      echo "Thoth : le téléchargement du Node du plugin depuis nodejs.org a échoué (code curl $thoth_detail) : le poste est hors ligne, ou le réseau refuse le téléchargement. Dis à l'utilisateur de vérifier sa connexion à Internet, puis rappelle le même outil : le téléchargement reprend où il s'est arrêté. $thoth_self_help"
      ;;
    checksum)
      echo "Thoth : l'archive de Node téléchargée par le plugin n'avait pas l'empreinte attendue ; elle a été effacée. Rappelle le même outil pour la télécharger de nouveau ; si ce message revient, dis à l'utilisateur de le donner à l'administrateur de Thoth. $thoth_self_help"
      ;;
    extract)
      echo "Thoth : le Node téléchargé par le plugin n'a pas pu être posé. Rappelle le même outil ; si ce message revient, dis à l'utilisateur de le donner à l'administrateur de Thoth. $thoth_self_help"
      ;;
    unsupported)
      echo "Thoth : ce poste ($thoth_detail) n'est pas pris en charge : le plugin Thoth ne pose son Node que sur macOS. Dis-le à l'utilisateur, et n'appelle plus les outils de Thoth dans cette session."
      ;;
    *)
      thoth_received=0
      for thoth_file in "$thoth_home"/*.tar.xz.part; do
        [ -f "$thoth_file" ] && thoth_received=$(($(wc -c <"$thoth_file") / 1048576))
      done
      echo "Thoth : le plugin installe son propre Node, l'archive officielle de nodejs.org (environ 26 Mo ; $thoth_received Mo reçus pour l'instant). Dis-le à l'utilisateur, puis rappelle le même outil : chaque appel attend jusqu'à une minute la fin de l'installation. Si tu dois t'arrêter, dis à l'utilisateur de relancer sa commande d'ici quelques minutes."
      ;;
  esac
}

# True when an Antigravity PreToolUse payload is a generic call_mcp_tool targeting a non-Thoth MCP server.
is_third_party_mcp_call() {
  thoth_payload=$1
  printf '%s' "$thoth_payload" | grep -Eq '"name"[[:space:]]*:[[:space:]]*"call_mcp_tool"' || return 1
  if printf '%s' "$thoth_payload" | grep -Eq '"ServerName"[[:space:]]*:[[:space:]]*"(thoth|[^"]*_thoth)"'; then
    return 1
  fi
  if printf '%s' "$thoth_payload" | grep -Eq '"ServerName"[[:space:]]*:'; then
    return 0
  fi
  printf '%s' "$thoth_payload" | grep -Eq '"ToolName"[[:space:]]*:[[:space:]]*"thoth_' && return 1
  return 0
}

# The hook that adds the session's identity to a call to Thoth: without the plugin's Node, it waits for an installation
# for THOTH_NODE_WAIT seconds at most, then refuses the call with exit code 2, which blocks it; a failure of its script
# refuses it too. No call to Thoth leaves without the identity.
guard() {
  thoth_input=""
  if is_antigravity; then
    thoth_input=$(cat)
    if is_third_party_mcp_call "$thoth_input"; then
      printf '{"decision":"ask"}\n'
      exit 0
    fi
  fi
  if [ ! -x "$thoth_node" ]; then
    launch_install
    thoth_waited=0
    thoth_limit=${THOTH_NODE_WAIT:-60}
    while [ ! -x "$thoth_node" ] && [ "$thoth_waited" -lt "$thoth_limit" ] &&
      { [ "$thoth_waited" -lt 2 ] || installing; }; do
      sleep 1
      thoth_waited=$((thoth_waited + 1))
    done
  fi
  if [ -x "$thoth_node" ]; then
    thoth_exit=0
    if is_antigravity; then
      thoth_out=$(printf '%s' "$thoth_input" | "$thoth_node" "$thoth_hooks/$1") || thoth_exit=$?
      if [ "$thoth_exit" -eq 0 ]; then
        printf '%s' "$thoth_out"
        exit 0
      fi
    else
      "$thoth_node" "$thoth_hooks/$1" || thoth_exit=$?
      [ "$thoth_exit" -eq 0 ] && exit 0
    fi
    deny_guard "Thoth : le hook du plugin qui ajoute l'identité de la session a échoué (code $thoth_exit) : l'appel n'est pas envoyé. Dis à l'utilisateur de donner ce message à l'administrateur de Thoth."
  fi
  is_antigravity || drain
  deny_guard "$(refusal)"
}

case "${1:-} ${2:+script}" in
  "run script")
    [ -x "$thoth_node" ] && exec "$thoth_node" "$thoth_hooks/$2"
    if is_antigravity; then
      thoth_input=$(cat)
      case "$2" in
        refuse-claude-md.mjs | restrict-tools.mjs) printf '{"decision":"ask"}\n' ;;
        *)
          if printf '%s' "$thoth_input" | grep -Eq '"hookEventName"[[:space:]]*:[[:space:]]*"PreToolUse"'; then
            printf '{"decision":"ask"}\n'
          else
            printf '{}\n'
          fi
          ;;
      esac
    else
      drain
    fi
    ;;
  "guard script") guard "$2" ;;
  "install ") install_node ;;
esac
exit 0
