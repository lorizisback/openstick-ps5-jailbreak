#!/usr/bin/env bash
# OpenStick PS5 Jailbreak installer
# Sets up the OpenStick as a split-DNS + HTTPS host for the Galberik 2.0
# Full-HEN chain, with optional boot autostart and status LEDs.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="/opt/ps5-jailbreak"
CONF_DIR="/etc/ps5-jailbreak"
CONF_FILE="$CONF_DIR/config.env"
SERVICE_USER=""
SERVICE_GROUP=""
DNS_USER=""
DNS_GROUP=""

MODE="install"
ASSUME_YES=0
ARG_IP=""
ARG_AUTOSTART=""
ARG_LED=""
ARG_USER=""
ARG_UPSTREAM=""

if [ -t 1 ]; then
  C_RESET=$'\033[0m'; C_BOLD=$'\033[1m'; C_DIM=$'\033[2m'
  C_GREEN=$'\033[32m'; C_YELLOW=$'\033[33m'; C_RED=$'\033[31m'; C_CYAN=$'\033[36m'
else
  C_RESET=""; C_BOLD=""; C_DIM=""; C_GREEN=""; C_YELLOW=""; C_RED=""; C_CYAN=""
fi

info()  { printf '%s\n' "$*"; }
ok()    { printf '%s%s%s\n' "$C_GREEN" "$*" "$C_RESET"; }
warn()  { printf '%sWARNING:%s %s\n' "$C_YELLOW" "$C_RESET" "$*" >&2; }
die()   { printf '%sERROR:%s %s\n' "$C_RED" "$C_RESET" "$*" >&2; exit 1; }
title() { printf '\n%s%s%s\n' "$C_BOLD$C_CYAN" "$*" "$C_RESET"; }
rule()  { printf '%s\n' "------------------------------------------------------------"; }

usage() {
  cat <<'USAGE'
OpenStick PS5 Jailbreak installer

Usage:
  sudo ./setup.sh                 interactive setup / reconfigure
  sudo ./setup.sh --update        reinstall the current repo core, keeping config
  sudo ./setup.sh --uninstall     remove the server, services, LED support and config
  sudo ./setup.sh --yes           accept defaults (non-interactive)
  sudo ./setup.sh --ip 192.168.1.50
  sudo ./setup.sh --autostart yes|no
  sudo ./setup.sh --led yes|no
  sudo ./setup.sh --user USER
  sudo ./setup.sh --upstream DNS_IP
  ./setup.sh --version
  ./setup.sh --help

Update later:
  ps5jb update                    git pull in the repo, then apply the update

Install path: /opt/ps5-jailbreak
Config:       /etc/ps5-jailbreak/config.env
USAGE
}

normalize_bool() {
  case "$(printf '%s' "$1" | tr '[:upper:]' '[:lower:]')" in
    y|yes|1|true|on) echo yes ;;
    n|no|0|false|off) echo no ;;
    *) die "expected yes or no, got: $1" ;;
  esac
}

ORIGINAL_ARGS=("$@")
while [ $# -gt 0 ]; do
  case "$1" in
    --update|--uninstall)
      [ "$MODE" = "install" ] || [ "$MODE" = "${1#--}" ] || die "--update and --uninstall are mutually exclusive"
      MODE="${1#--}"; shift ;;
    --yes|-y) ASSUME_YES=1; shift ;;
    --ip) [ $# -ge 2 ] || die "--ip needs an IPv4 address"; ARG_IP="$2"; shift 2 ;;
    --autostart) [ $# -ge 2 ] || die "--autostart needs yes|no"; ARG_AUTOSTART="$(normalize_bool "$2")"; shift 2 ;;
    --led) [ $# -ge 2 ] || die "--led needs yes|no"; ARG_LED="$(normalize_bool "$2")"; shift 2 ;;
    --user) [ $# -ge 2 ] || die "--user needs a username"; ARG_USER="$2"; shift 2 ;;
    --upstream) [ $# -ge 2 ] || die "--upstream needs an IPv4 address"; ARG_UPSTREAM="$2"; shift 2 ;;
    --help|-h) usage; exit 0 ;;
    --version) ( . "$REPO_DIR/VERSION"; echo "$PS5JB_VERSION" ) ; exit 0 ;;
    *) die "unknown argument: $1 (run --help)" ;;
  esac
done

if [ "$(id -u)" -ne 0 ]; then
  if [ -t 0 ] && [ "${PS5JB_NO_SUDO:-0}" != "1" ] && command -v sudo >/dev/null 2>&1; then
    exec sudo -- "$0" "${ORIGINAL_ARGS[@]}"
  fi
  die "run with sudo: sudo $0 $*"
fi

if [ ! -f "$REPO_DIR/core/tester_host.py" ] || [ ! -f "$REPO_DIR/deploy/dnsmasq.conf.in" ]; then
  die "run setup.sh from the root of the openstick-ps5-jailbreak git clone"
fi
. "$REPO_DIR/VERSION"
REPO_VERSION="$PS5JB_VERSION"

validate_ip() {
  [[ "$1" =~ ^([0-9]{1,3}\.){3}[0-9]{1,3}$ ]] || return 1
  local a b c d
  IFS=. read -r a b c d <<< "$1"
  local n
  for n in "$a" "$b" "$c" "$d"; do
    [ "$n" -le 255 ] || return 1
  done
  [ "$a" -ne 0 ] || return 1
  return 0
}

pause() {
  [ "$ASSUME_YES" -eq 1 ] && return 0
  [ -t 0 ] || return 0
  read -r -p "Press Enter to continue..." _ || true
}

ask_yes_no() {
  local prompt="$1" default="$2" reply suffix
  if [ "$default" = "yes" ]; then suffix="[Y/n]"; else suffix="[y/N]"; fi
  if [ "$ASSUME_YES" -eq 1 ] || [ "$MODE" = "update" ] || [ ! -t 0 ]; then
    echo "$default"
    return 0
  fi
  while true; do
    read -r -p "$prompt $suffix " reply || reply=""
    reply="${reply:-$default}"
    case "$(printf '%s' "$reply" | tr '[:upper:]' '[:lower:]')" in
      y|yes) echo yes; return 0 ;;
      n|no) echo no; return 0 ;;
      *) warn "Please answer yes or no." ;;
    esac
  done
}

detect_ip() {
  local ip=""
  ip="$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for (i=1;i<=NF;i++) if ($i=="src") {print $(i+1); exit}}' || true)"
  if [ -z "$ip" ]; then
    ip="$(ip -4 -o addr show scope global 2>/dev/null | awk '$2 !~ /^(lo|usb|docker|br-)/ {split($4,a,"/"); print a[1]; exit}' || true)"
  fi
  if [ -z "$ip" ]; then
    ip="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"
  fi
  printf '%s' "$ip"
}

detect_upstream() {
  local ip="$1" ns=""
  for ns in $(awk '/^nameserver[[:space:]]/{print $2}' /etc/resolv.conf 2>/dev/null); do
    if validate_ip "$ns" && [ "$ns" != "$ip" ]; then
      printf '%s' "$ns"
      return 0
    fi
  done
  printf '1.1.1.1'
}

ensure_deps() {
  local need=()
  if ! command -v systemctl >/dev/null 2>&1; then
    die "systemd is required (systemctl not found)."
  fi
  if ! command -v apt-get >/dev/null 2>&1; then
    die "This installer supports Debian/apt-based OpenStick images (apt-get not found)."
  fi
  command -v python3 >/dev/null 2>&1 || need+=(python3)
  command -v ip >/dev/null 2>&1 || need+=(iproute2)
  command -v ss >/dev/null 2>&1 || need+=(iproute2)
  [ -x /usr/sbin/dnsmasq ] || need+=(dnsmasq-base)
  command -v git >/dev/null 2>&1 || need+=(git)
  command -v openssl >/dev/null 2>&1 || need+=(openssl)
  if command -v python3 >/dev/null 2>&1 && ! python3 -c 'import ssl,lzma' >/dev/null 2>&1; then
    need+=(python3-lzma)
  fi
  if [ "${#need[@]}" -gt 0 ]; then
    info "Installing missing dependencies: ${need[*]}"
    DEBIAN_FRONTEND=noninteractive apt-get update -qq || die "apt-get update failed (internet needed for dependencies)."
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${need[@]}" || die "Could not install: ${need[*]}"
  fi
  command -v python3 >/dev/null 2>&1 || die "python3 is required."
  python3 -c 'import ssl,lzma' >/dev/null 2>&1 || die "python3 ssl/lzma modules are required."
  [ -x /usr/sbin/dnsmasq ] || die "dnsmasq is required (/usr/sbin/dnsmasq missing)."
  command -v git >/dev/null 2>&1 || die "git is required for updates."
  command -v openssl >/dev/null 2>&1 || die "openssl is required for the self-signed certificate."
  command -v ip >/dev/null 2>&1 || die "iproute2 is required."
  command -v ss >/dev/null 2>&1 || die "ss (iproute2) is required."
  ok "Dependencies ready (python3, dnsmasq, git, openssl)."
}

load_existing() {
  EXISTING=0
  EXISTING_IP=""; EXISTING_UPSTREAM=""; EXISTING_USER=""; EXISTING_AUTOSTART=""; EXISTING_LED=""; EXISTING_VERSION=""
  if [ -r "$CONF_FILE" ]; then
    # shellcheck disable=SC1090
    . "$CONF_FILE"
    EXISTING=1
    EXISTING_IP="${PS5JB_IP:-}"
    EXISTING_UPSTREAM="${PS5JB_UPSTREAM:-}"
    EXISTING_USER="${PS5JB_USER:-}"
    EXISTING_AUTOSTART="${PS5JB_AUTOSTART:-}"
    EXISTING_LED="${PS5JB_LED:-}"
    EXISTING_VERSION="${PS5JB_VERSION:-}"
    # The config's PS5JB_VERSION is the *installed* version; the repo VERSION
    # is the version being applied. Keep the latter for update/summary.
    PS5JB_VERSION="$REPO_VERSION"
  fi
}

choose_service_user() {
  local candidate=""
  if [ -n "$ARG_USER" ]; then
    candidate="$ARG_USER"
  elif [ -n "$EXISTING_USER" ]; then
    candidate="$EXISTING_USER"
  elif [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != "root" ]; then
    candidate="$SUDO_USER"
  elif id -u user >/dev/null 2>&1; then
    candidate="user"
  else
    candidate="root"
  fi
  id "$candidate" >/dev/null 2>&1 || die "service user does not exist: $candidate"
  SERVICE_USER="$candidate"
  SERVICE_GROUP="$(id -gn "$candidate")"
  if [ "$SERVICE_USER" = "root" ]; then
    warn "The exploit host will run as root because no non-root service user was selected."
    if id -u nobody >/dev/null 2>&1; then DNS_USER="nobody"; else DNS_USER="root"; fi
  else
    DNS_USER="$SERVICE_USER"
  fi
  DNS_GROUP="$(id -gn "$DNS_USER")"
  info "Host service user: $SERVICE_USER:$SERVICE_GROUP (DNS user: $DNS_USER:$DNS_GROUP)"
}

stop_services() {
  ACTIVE_UNITS=()
  local unit
  for unit in ps5-jailbreak-dns.service ps5-jailbreak.service; do
    if systemctl is-active --quiet "$unit" 2>/dev/null; then
      ACTIVE_UNITS+=("$unit")
    fi
  done
  systemctl stop ps5-jailbreak.service ps5-jailbreak-dns.service ps5jb-led.service 2>/dev/null || true
  sleep 1
}

copy_core() {
  local beacon_tmp="" cert_tmp=""
  if [ -f "$INSTALL_DIR/beacons.jsonl" ]; then
    beacon_tmp="$(mktemp)"; cp -p "$INSTALL_DIR/beacons.jsonl" "$beacon_tmp"
  fi
  if [ -f "$INSTALL_DIR/certs/localhost.pem" ]; then
    cert_tmp="$(mktemp)"; cp -p "$INSTALL_DIR/certs/localhost.pem" "$cert_tmp"
  fi
  rm -rf "$INSTALL_DIR"
  install -d -m 755 "$INSTALL_DIR"
  cp -a "$REPO_DIR/core/." "$INSTALL_DIR/"
  cp -a "$REPO_DIR/deploy" "$INSTALL_DIR/deploy"
  cp -a "$REPO_DIR/VERSION" "$INSTALL_DIR/VERSION"
  for f in README.md CREDITS.md LICENSE MAINTAINING.md; do
    [ -f "$REPO_DIR/$f" ] && cp -a "$REPO_DIR/$f" "$INSTALL_DIR/$f"
  done
  [ -d "$REPO_DIR/assets" ] && cp -a "$REPO_DIR/assets" "$INSTALL_DIR/assets"
  install -d -m 700 "$INSTALL_DIR/certs"
  if [ -n "$cert_tmp" ]; then
    cp -p "$cert_tmp" "$INSTALL_DIR/certs/localhost.pem"
    rm -f "$cert_tmp"
    info "Preserved existing TLS certificate."
  else
    info "Generating a self-signed TLS certificate for manuals.playstation.net..."
    local kt ct
    kt="$(mktemp)"; ct="$(mktemp)"
    if ! openssl req -x509 -newkey rsa:2048 -nodes -keyout "$kt" -out "$ct" -days 3650 \
         -subj "/CN=manuals.playstation.net" \
         -addext "subjectAltName=DNS:manuals.playstation.net" >/dev/null 2>&1; then
      openssl req -x509 -newkey rsa:2048 -nodes -keyout "$kt" -out "$ct" -days 3650 \
        -subj "/CN=manuals.playstation.net" >/dev/null 2>&1 || { rm -f "$kt" "$ct"; die "openssl could not generate a certificate."; }
    fi
    cat "$ct" "$kt" > "$INSTALL_DIR/certs/localhost.pem"
    rm -f "$kt" "$ct"
  fi
  chmod 600 "$INSTALL_DIR/certs/localhost.pem"
  local hen_lzma="$INSTALL_DIR/artifacts/aniketoshen-1400/bootstrapper.elf.lzma"
  local hen_elf="$INSTALL_DIR/artifacts/aniketoshen-1400/bootstrapper.elf"
  if [ -f "$hen_lzma" ] && [ ! -f "$hen_elf" ]; then
    info "Preparing the HEN bootstrapper (one-time unpack)..."
    python3 - "$hen_lzma" "$hen_elf" <<'PY'
import lzma, shutil, sys
with lzma.open(sys.argv[1], "rb") as src, open(sys.argv[2], "wb") as dst:
    shutil.copyfileobj(src, dst)
PY
    chmod 755 "$hen_elf"
  fi
  if [ -n "$beacon_tmp" ]; then
    cp -p "$beacon_tmp" "$INSTALL_DIR/beacons.jsonl"
    rm -f "$beacon_tmp"
  fi
  chown -R "$SERVICE_USER:$SERVICE_GROUP" "$INSTALL_DIR"
  chmod 755 "$INSTALL_DIR"
  ok "Core installed to $INSTALL_DIR ($PS5JB_VERSION, Kraken testing $KRAKEN_TESTING_COMMIT, AniketosHEN $ANIKETOSHEN_VERSION)."
}

write_config() {
  install -d -m 755 "$CONF_DIR"
  {
    printf 'PS5JB_VERSION=%q\n' "$PS5JB_VERSION"
    printf 'PS5JB_KRAKEN_COMMIT=%q\n' "$KRAKEN_TESTING_COMMIT"
    printf 'PS5JB_HEN_VERSION=%q\n' "$ANIKETOSHEN_VERSION"
    printf 'PS5JB_IP=%q\n' "$IP"
    printf 'PS5JB_UPSTREAM=%q\n' "$UPSTREAM"
    printf 'PS5JB_USER=%q\n' "$SERVICE_USER"
    printf 'PS5JB_AUTOSTART=%q\n' "$AUTOSTART"
    printf 'PS5JB_LED=%q\n' "$LED_ENABLED"
    printf 'PS5JB_SOURCE=%q\n' "$REPO_DIR"
  } > "$CONF_FILE"
  chmod 644 "$CONF_FILE"
}

render_templates() {
  local led_after="" led_wants="" led_start="" led_stop=""
  if [ "$LED_ENABLED" = "yes" ]; then
    led_after=" ps5jb-led.service"
    led_wants=" ps5jb-led.service"
    led_start="ExecStartPost=-/usr/local/bin/ps5jb-led green"
    led_stop="ExecStopPost=-/usr/local/bin/ps5jb-led red"
  fi
  install -d -m 755 "$CONF_DIR"
  sed -e "s|@IP@|$IP|g" -e "s|@UPSTREAM@|$UPSTREAM|g" -e "s|@DNS_USER@|$DNS_USER|g" -e "s|@DNS_GROUP@|$DNS_GROUP|g" \
    "$REPO_DIR/deploy/dnsmasq.conf.in" > "$CONF_DIR/dnsmasq.conf"
  sed -e "s|@LED_AFTER@|$led_after|g" -e "s|@LED_WANTS@|$led_wants|g" \
      -e "s|@LED_START_POST@|$led_start|g" -e "s|@LED_STOP_POST@|$led_stop|g" \
      "$REPO_DIR/deploy/ps5-jailbreak-dns.service.in" > /etc/systemd/system/ps5-jailbreak-dns.service
  sed -e "s|@IP@|$IP|g" -e "s|@USER@|$SERVICE_USER|g" -e "s|@GROUP@|$SERVICE_GROUP|g" \
      -e "s|@LED_AFTER@|$led_after|g" -e "s|@LED_WANTS@|$led_wants|g" \
      "$REPO_DIR/deploy/ps5-jailbreak.service.in" > /etc/systemd/system/ps5-jailbreak.service
  install -m 755 "$REPO_DIR/deploy/ps5jb" /usr/local/bin/ps5jb
  if [ "$LED_ENABLED" = "yes" ]; then
    install -m 755 "$REPO_DIR/deploy/ps5jb-ledd" /usr/local/bin/ps5jb-ledd
    install -m 755 "$REPO_DIR/deploy/ps5jb-led" /usr/local/bin/ps5jb-led
    install -m 644 "$REPO_DIR/deploy/ps5jb-led.service" /etc/systemd/system/ps5jb-led.service
  else
    systemctl stop ps5jb-led.service 2>/dev/null || true
    systemctl disable ps5jb-led.service 2>/dev/null || true
    rm -f /etc/systemd/system/ps5jb-led.service /usr/local/bin/ps5jb-ledd /usr/local/bin/ps5jb-led
  fi
  /usr/sbin/dnsmasq --test --conf-file="$CONF_DIR/dnsmasq.conf" >/dev/null || die "dnsmasq config test failed."
  systemctl daemon-reload
}

apply_autostart() {
  local units=(ps5-jailbreak-dns.service ps5-jailbreak.service)
  if [ "$LED_ENABLED" = "yes" ]; then
    units=(ps5jb-led.service "${units[@]}")
  fi
  if [ "$AUTOSTART" = "yes" ]; then
    systemctl enable "${units[@]}" >/dev/null
  else
    systemctl disable "${units[@]}" >/dev/null 2>&1 || true
  fi
}

start_services() {
  local units=()
  if [ "$LED_ENABLED" = "yes" ]; then units+=(ps5jb-led.service); fi
  units+=("$@")
  systemctl start "${units[@]}" || {
    warn "Service start failed; recent logs:"
    systemctl --no-pager --full status "${units[@]}" 2>&1 | tail -40 || true
    die "Could not start services."
  }
  sleep 3
  local u
  for u in "${units[@]}"; do
    systemctl is-active --quiet "$u" || {
      warn "Recent logs for $u:"
      journalctl -u "$u" -n 30 --no-pager 2>&1 | tail -30 || true
      die "$u is not active."
    }
  done
  ok "Services started."
}

show_led_summary() {
  cat <<'LED'
Status LEDs (optional) use the OpenStick's three LEDs (red:power, green:wlan, blue:wan):

  DNS ready / idle                 solid green
  Exploit page loaded (chain runs) blinking blue, 0.5s on/off
  Exploit success (page YES)       green blink x10 @ 250ms (5s) -> solid green
  Exploit failure (NO / close /    red blink x10 @ 250ms (5s) -> solid green
    300s timeout)
  Server stopped / DNS down        solid red

LED
}

led_hardware_present() {
  [ -e /sys/class/leds/red:power/brightness ] && [ -e /sys/class/leds/green:wlan/brightness ] && [ -e /sys/class/leds/blue:wan/brightness ]
}

summary() {
  echo
  rule
  printf '%sOpenStick PS5 Jailbreak is ready%s\n' "$C_BOLD$C_GREEN" "$C_RESET"
  rule
  info "Installed:  $INSTALL_DIR  (v$PS5JB_VERSION, Kraken testing $KRAKEN_TESTING_COMMIT, AniketosHEN $ANIKETOSHEN_VERSION)"
  info "PS5 primary DNS:  $IP"
  info "PS5 secondary:    blank / 0.0.0.0"
  info "Autostart:        $AUTOSTART"
  info "Status LEDs:      $LED_ENABLED"
  info ""
  info "On the PS5: Settings > Network > Settings > Set Up Internet Connection"
  info "  > your network > Options > Advanced Settings > DNS Settings > Manual"
  info "  Primary: $IP   Secondary: blank or 0.0.0.0"
  info "Then open User's Guide, accept the certificate prompt once, wait for YES,"
  info "and press Load HEN. The host sends P3 kstuff + AniketosHEN to port 9021."
  info ""
  info "Controls:  ps5jb status | on | off | restart | host-on | host-off | logs"
  info "           ps5jb led green|red|blue|off|start|success|failure"
  info "Update:    ps5jb update   (git pull + re-apply; keeps your settings)"
  info "Uninstall: sudo $REPO_DIR/setup.sh --uninstall"
  if [ "$AUTOSTART" != "yes" ]; then
    warn "Autostart is off. Services are running now, but after a reboot run: ps5jb on"
  fi
  if [ "$LED_ENABLED" != "yes" ]; then
    info "Status LEDs are disabled. Re-run setup.sh to enable them."
  fi
  info ""
  warn "Experimental 14.00/14.10 chain: do not use Rest Mode. Keep a full power-off workflow."
  warn "HEN 2.1 is the Kraken-compatible build; official 2.1.3 is not compatible."
  info ""
}

intro() {
  echo
  rule
  printf '%sOpenStick PS5 Jailbreak installer%s\n' "$C_BOLD$C_CYAN" "$C_RESET"
  rule
  info "Version: $PS5JB_VERSION   |   Kraken testing: $KRAKEN_TESTING_COMMIT   |   AniketosHEN: $ANIKETOSHEN_VERSION"
  info ""
  info "This turns this OpenStick (Debian) into the DNS + HTTPS server for a"
  info "PS5 14.00 and 14.10 Galberik 2.0 Full-HEN jailbreak."
  info ""
  info "It installs:"
  info "  - a split DNS server: manuals.playstation.net -> this box;"
  info "    all other domains forwarded to this box's normal resolver"
  info "  - an HTTPS exploit host that serves the 2.0 page and sends"
  info "    P3 kstuff + AniketosHEN when you press Load HEN"
  info "  - service controls (ps5jb), optional boot autostart, optional LEDs"
  info "  - an update path: ps5jb update (git pull + re-apply)"
  info ""
  info "Requirements: Debian/OpenStick with systemd, internet during install,"
  info "and the PS5 on the same LAN. The PS5 DNS is set manually."
  info ""
  info "This is an experimental jailbreak. It does not modify your PS5; use"
  info "your own console/content and do not use Rest Mode on this chain."
  if [ "$EXISTING" -eq 1 ]; then
    info ""
    info "Existing install found: v${EXISTING_VERSION:-unknown}, IP ${EXISTING_IP:-unknown},"
    info "autostart ${EXISTING_AUTOSTART:-unknown}, LEDs ${EXISTING_LED:-unknown}."
    info "This run will reconfigure it; --update keeps settings without prompting."
  fi
  pause
}

# ---- main flow -------------------------------------------------------------

load_existing

if [ "$MODE" = "uninstall" ]; then
  if [ "$ASSUME_YES" -ne 1 ]; then
    if [ ! -t 0 ]; then
      die "non-interactive uninstall needs --yes: sudo $0 --uninstall --yes"
    fi
    info "This will stop the jailbreak services and remove /opt/ps5-jailbreak,"
    info "/etc/ps5-jailbreak and the ps5jb commands. The git clone is kept."
    read -r -p "Uninstall? [y/N] " reply || reply=""
    case "$(printf '%s' "$reply" | tr '[:upper:]' '[:lower:]')" in
      y|yes) ;;
      *) info "Cancelled."; exit 0 ;;
    esac
  fi
  units=()
  for unit in ps5-jailbreak.service ps5-jailbreak-dns.service ps5jb-led.service; do
    state="$(systemctl show -p LoadState -p ActiveState "$unit")" || die "Cannot inspect $unit; no files removed."
    # A missing unit file can still have a running service.
    if [[ "$state" == *"LoadState=not-found"* && "$state" == *"ActiveState=inactive"* ]]; then
      continue
    fi
    units+=("$unit")
  done
  if [ "${#units[@]}" -gt 0 ]; then
    systemctl stop "${units[@]}" || die "Could not stop services; no files removed."
    systemctl disable "${units[@]}" || die "Could not disable services; no files removed."
  fi
  rm -f /etc/systemd/system/ps5-jailbreak.service /etc/systemd/system/ps5-jailbreak-dns.service \
        /etc/systemd/system/ps5jb-led.service
  systemctl daemon-reload || die "Could not reload systemd; installation data and configuration kept."
  rm -f /usr/local/bin/ps5jb /usr/local/bin/ps5jb-led /usr/local/bin/ps5jb-ledd
  rm -rf "$INSTALL_DIR" "$CONF_DIR"
  rm -f /run/ps5jb-led.sock
  ok "Uninstalled. The repository at $REPO_DIR was kept."
  exit 0
fi

if [ "$MODE" = "update" ]; then
  [ "$EXISTING" -eq 1 ] || die "No existing install found at $CONF_FILE. Run setup.sh first."
  ASSUME_YES=1
  info "Updating installed v${EXISTING_VERSION:-unknown} -> v$PS5JB_VERSION"
  IP="${ARG_IP:-$EXISTING_IP}"
  [ -n "$IP" ] || IP="$(detect_ip)"
  validate_ip "$IP" || die "invalid or undetected IP: $IP"
  UPSTREAM="${ARG_UPSTREAM:-$EXISTING_UPSTREAM}"
  if [ -z "$UPSTREAM" ] || ! validate_ip "$UPSTREAM"; then UPSTREAM="$(detect_upstream "$IP")"; fi
  if [ "$UPSTREAM" = "$IP" ]; then UPSTREAM="1.1.1.1"; fi
  AUTOSTART="${ARG_AUTOSTART:-$EXISTING_AUTOSTART}"
  [ -n "$AUTOSTART" ] || AUTOSTART="yes"
  LED_ENABLED="${ARG_LED:-$EXISTING_LED}"
  [ -n "$LED_ENABLED" ] || LED_ENABLED="no"
  if [ "$LED_ENABLED" = "yes" ] && ! led_hardware_present; then
    warn "Status LEDs not detected; disabling LED support."
    LED_ENABLED="no"
  fi
  if [ -n "$ARG_USER" ]; then SERVICE_USER="$ARG_USER"; fi
  if [ -n "$ARG_USER" ]; then
    id "$SERVICE_USER" >/dev/null 2>&1 || die "service user does not exist: $SERVICE_USER"
    SERVICE_GROUP="$(id -gn "$SERVICE_USER")"
    if [ "$SERVICE_USER" = "root" ]; then DNS_USER="nobody"; else DNS_USER="$SERVICE_USER"; fi
    DNS_GROUP="$(id -gn "$DNS_USER")"
  else
    SERVICE_USER="${EXISTING_USER:-${SUDO_USER:-}}"
    [ -n "$SERVICE_USER" ] || SERVICE_USER="root"
    id "$SERVICE_USER" >/dev/null 2>&1 || die "service user does not exist: $SERVICE_USER"
    SERVICE_GROUP="$(id -gn "$SERVICE_USER")"
    if [ "$SERVICE_USER" = "root" ]; then DNS_USER="nobody"; else DNS_USER="$SERVICE_USER"; fi
    DNS_GROUP="$(id -gn "$DNS_USER")"
  fi
  ensure_deps
  stop_services
  copy_core
  write_config
  render_templates
  apply_autostart
  if [ "${#ACTIVE_UNITS[@]}" -gt 0 ]; then
    start_services "${ACTIVE_UNITS[@]}"
  else
    info "Services were stopped before the update; they were left stopped."
  fi
  summary
  exit 0
fi

# Interactive install / reconfigure
intro
ensure_deps
DETECTED_IP="$(detect_ip)"
DEFAULT_IP="${ARG_IP:-$DETECTED_IP}"
[ -n "$DEFAULT_IP" ] || DEFAULT_IP="$EXISTING_IP"
[ -n "$DEFAULT_IP" ] || die "Could not detect this box's LAN IP. Use --ip."
if [ -n "$ARG_IP" ]; then
  IP="$ARG_IP"
elif [ "$ASSUME_YES" -eq 1 ] || [ ! -t 0 ]; then
  IP="${DEFAULT_IP}"
else
  info "Detected LAN IP: ${DETECTED_IP:-unknown}${EXISTING_IP:+   (last configured: $EXISTING_IP)}"
  while true; do
    read -r -p "IP address the PS5 will use as DNS [$DEFAULT_IP]: " reply || reply=""
    reply="${reply:-$DEFAULT_IP}"
    if validate_ip "$reply"; then IP="$reply"; break; fi
    warn "Enter a valid IPv4 address."
  done
fi
validate_ip "$IP" || die "invalid IP: $IP"
if ! ip -4 addr show | grep -q "inet $IP/"; then
  warn "IP $IP is not currently assigned to an interface. Make sure it is a permanent/reserved address."
fi
UPSTREAM="${ARG_UPSTREAM:-$EXISTING_UPSTREAM}"
if [ -z "$UPSTREAM" ] || ! validate_ip "$UPSTREAM"; then UPSTREAM="$(detect_upstream "$IP")"; fi
if [ "$UPSTREAM" = "$IP" ]; then UPSTREAM="1.1.1.1"; fi
choose_service_user
info ""
info "PS5 DNS will be: $IP"
info "Other DNS queries forward to: $UPSTREAM"
pause
stop_services
copy_core

# Autostart
if [ -n "$ARG_AUTOSTART" ]; then
  AUTOSTART="$ARG_AUTOSTART"
elif [ -n "$EXISTING_AUTOSTART" ]; then
  AUTOSTART="$EXISTING_AUTOSTART"
else
  AUTOSTART="yes"
fi
title "Autostart"
info "Start the DNS and exploit host automatically when this OpenStick boots?"
AUTOSTART="$(ask_yes_no "Enable autostart?" "$AUTOSTART")"
if [ "$AUTOSTART" = "no" ]; then
  info "Services will still be started now, but you will need 'ps5jb on' after each reboot."
fi

# Status LED
title "Status LEDs"
LED_ENABLED="no"
if ! led_hardware_present; then
  warn "No OpenStick status LEDs detected on this device; skipping LED support."
else
  if [ -n "$ARG_LED" ]; then
    LED_ENABLED="$ARG_LED"
  elif [ -n "$EXISTING_LED" ]; then
    LED_ENABLED="$EXISTING_LED"
  else
    LED_ENABLED="yes"
  fi
  show_led_summary
  info ""
  LED_ENABLED="$(ask_yes_no "Use the status LEDs?" "$LED_ENABLED")"
fi

# Apply
write_config
render_templates
apply_autostart
start_services ps5-jailbreak-dns.service ps5-jailbreak.service
summary
