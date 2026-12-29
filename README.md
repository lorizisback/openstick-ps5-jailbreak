# OpenStick PS5 Jailbreak

A turn-key DNS + HTTPS host for the **Galberik 2.0 Full-HEN** PS5 14.10 jailbreak,
built for the **OpenStick (UZ801 / MSM8916) Debian** device.

Clone it, run the setup wizard, point your PS5 DNS at the OpenStick, and use
User's Guide to jailbreak the console. Optional boot autostart and optional
status LEDs are part of the wizard.

> **Unofficial community project.** Not affiliated with Sony, Kraken, AniketosHEN,
> or the OpenStick project. Experimental 14.10 chain: do not use Rest Mode and
> do not run a real PSN account on a jailbroken console.

## Features

- Split DNS: `manuals.playstation.net` and subdomains resolve to the OpenStick;
  all other queries are forwarded to the box's normal resolver, so PS5
  internet/PSN DNS keeps working.
- HTTPS exploit page + **P3 kstuff → AniketosHEN** handoff from the built-in
  **Load HEN** button.
- **Wizard**: intro → install core → autostart? → status LEDs? → finish.
- **Autostart** optional (enabled with `ps5jb enable`, disabled with `ps5jb disable`).
- **Status LEDs** optional: solid green when ready, blue while exploiting,
  green/red blink patterns for success/failure, red when stopped.
- **Updatable**: `ps5jb update` does a `git pull` and re-applies the new core
  while preserving your IP/autostart/LED settings.
- HEN is pre-unpacked at install time so **Load HEN** does not lose seconds to
  decompression after User's Guide closes.
- Core-only bundle (~17 MB); no telemetry by default.

## Supported

- **OpenStick / UZ801** (and similar Debian 13 aarch64 sticks) with systemd,
  `apt`, and the OpenStick LED sysfs nodes.
- **PS5 firmware 14.10** with the Galberik 2.0 experimental chain.
  The host also carries the 14.00 full page for the same 2.0 chain; other
  firmware branches are upstream testing work and are not the focus here.
- HEN: **AniketosHEN 2.1** (Kraken-compatible port). Do **not** update HEN to
  official 2.1.3 via the HEN Update Manager — it is incompatible with this loader.

## Requirements

- OpenStick on the same LAN as the PS5, with a **permanent/reserved IP**
  (DHCP reservation recommended).
- Internet during install, for `python3`, `dnsmasq-base`, `git`, `openssl` if missing.
- The PS5 DNS must be set manually to the OpenStick IP.
- A full power-off workflow; **do not use Rest Mode** on this experimental chain.

## Quick start

```sh
git clone https://github.com/lorizisback/openstick-ps5-jailbreak.git
cd openstick-ps5-jailbreak
sudo ./setup.sh
```

The wizard walks through:

1. **Intro** — what it will install and what it does.
2. **Install core** — detects the LAN IP (you can override it), installs missing
   dependencies, copies the core to `/opt/ps5-jailbreak`, and creates a
   self-signed TLS certificate.
3. **Autostart?** — start DNS + exploit host when the OpenStick boots.
4. **Status LEDs?** — shows the LED summary, detects the OpenStick LEDs, and
   asks whether to enable them.
5. **Finish** — starts the services and prints the PS5 DNS/User's Guide steps.

Non-interactive options:

```sh
sudo ./setup.sh --yes
sudo ./setup.sh --yes --ip 192.168.50.185 --autostart yes --led yes
```

## PS5 setup

1. **Settings → Network → Settings → Set Up Internet Connection → your network →
   Options → Advanced Settings → DNS Settings → Manual**
   - **Primary DNS:** the OpenStick's IP (printed by setup)
   - **Secondary DNS:** blank or `0.0.0.0`
2. Open **User's Guide**.
3. Accept the self-signed certificate prompt once.
4. Wait for **YES — KRAKEN 2.0 WORKED!**
5. Press **Load HEN**. Back out to Home; the OpenStick sends P3 kstuff +
   AniketosHEN after the Guide closes.

If the chain reports a tail/candidate miss, fully power off the PS5 (not just
reopen User's Guide), wait ~10 seconds, power on, and retry.

## Status LEDs

The OpenStick has three separate LEDs (`red:power`, `green:wlan`, `blue:wan`).
The stock `led-test` command is still the sequential red→green→blue tester and
is not used by the jailbreak. The project controls the LEDs with `ps5jb-ledd` /
`ps5jb-led`.

| State | LED |
|---|---|
| Boot, before DNS is ready | solid red |
| DNS up / waiting for exploit page | **solid green** |
| User's Guide loads the exploit page | **blinking blue**, 0.5 s on/off |
| Page shows **YES** (probe success) | **green blink ×10** @ 250 ms (5 s), then solid green |
| Page shows **NO**, Guide closes with no result, or 300 s timeout | **red blink ×10** @ 250 ms (5 s), then solid green |
| `ps5jb off` / DNS down | solid red |

Manual control: `ps5jb led green|red|blue|off|start|success|failure` (or
`ps5jb-led …` directly). LEDs are disabled automatically if the nodes are not
present; re-run setup to enable them.

## Controls

```sh
ps5jb status          # service state + version
ps5jb on | off        # start / stop DNS + exploit host (LED green / red)
ps5jb restart
ps5jb host-on         # start / stop only the exploit host; DNS stays up
ps5jb host-off
ps5jb logs            # follow logs
ps5jb led green       # manual LED override (if LEDs enabled)
ps5jb enable          # enable boot autostart
ps5jb disable         # disable boot autostart (does not stop running services)
ps5jb update          # git pull the repo, then apply the update
ps5jb version         # installed version + source commit
```

`ps5jb host-off` keeps the split DNS forwarding alive, so the PS5 can keep its
manual DNS while the exploit host is off. `ps5jb off` stops the DNS too; if you
use it, either run `ps5jb on` again or set the PS5 DNS back to Automatic.

## Updating

The repository is the update source. Keep the git clone; the installer records
its path.

```sh
ps5jb update
```

This runs `git pull --ff-only` in the clone, then `setup.sh --update`
non-interactively. The update:

- replaces `/opt/ps5-jailbreak` with the new core,
- keeps your IP, autostart, LED choice, service user, TLS certificate, and
  `beacons.jsonl`,
- re-renders and reinstalls the unit files,
- restarts services only if they were running before,
- preserves autostart enabled/disabled state.

You can also do it by hand:

```sh
cd openstick-ps5-jailbreak
git pull --ff-only
sudo ./setup.sh --update
```

When a new exploit is released, this repo's `core/` will be refreshed and
`VERSION` bumped; then `ps5jb update` picks it up. If the new exploit needs new
dependencies, `setup.sh --update` installs them.

## Changing options

- **Autostart:** `ps5jb enable` / `ps5jb disable`.
- **LEDs:** re-run `sudo ./setup.sh` and answer the LED question again.
- **IP:** re-run `sudo ./setup.sh` and enter a new IP, or
  `sudo ./setup.sh --update --ip <new-ip>`.
- **Uninstall:** `sudo ./setup.sh --uninstall` (keeps the repo). Removes
  `/opt/ps5-jailbreak`, `/etc/ps5-jailbreak`, units and `ps5jb` commands.

## How it works

| Component | Path / port |
|---|---|
| Split DNS (`dnsmasq`) | `192.168.x.x:53` — manuals → this box; others → normal resolver |
| HTTPS exploit host (Python) | `:443` — serves the 2.0 page; sends P3 + HEN after Load HEN |
| LED daemon (root) | Unix socket `/run/ps5jb-led.sock`; drives `/sys/class/leds/*` |
| Core | `/opt/ps5-jailbreak` |
| Config | `/etc/ps5-jailbreak/config.env` |
| Services | `ps5-jailbreak-dns`, `ps5-jailbreak`, optional `ps5jb-led` |

The host runs as the non-root service user (usually the user who ran `sudo`)
with only `CAP_NET_BIND_SERVICE`. dnsmasq binds the chosen LAN IP specifically,
so it can coexist with OpenStick's existing NetworkManager dnsmasq listeners on
`127.0.0.1` and `192.168.5.1`.

**Telemetry:** disabled by default. Beacons are written to
`/opt/ps5-jailbreak/beacons.jsonl`. To relay to a Kraken calibration collector,
set `collector_url` in `/opt/ps5-jailbreak/relay_config.json` and run
`ps5jb restart`.

## Troubleshooting

- **User's Guide shows a certificate warning:** expected; the certificate is
  self-signed and generated on install. Accept it once.
- **Page does not load / DNS timeout:** check `ps5jb status`, confirm the PS5
  primary DNS equals the OpenStick IP, and try
  `dig @<openstick-ip> manuals.playstation.net` from another LAN machine
  (expect the OpenStick IP). External names should also resolve.
- **`ps5jb off` left the PS5 without DNS:** expected; run `ps5jb on` or restore
  PS5 DNS to Automatic. Prefer `ps5jb host-off` when keeping manual DNS.
- **Load HEN does nothing:** make sure the 2.0 probe showed YES and TCP 9021 was
  left open; check `ps5jb logs`. A full power cycle of the PS5 is often needed
  after a failed attempt.
- **No LEDs / LEDs disabled:** the installer checks for
  `red:power`, `green:wlan`, `blue:wan`. Re-run `sudo ./setup.sh` to enable.
- **Port 443 or 53 in use:** stop the conflicting service; the installer binds
  the chosen IP for DNS and `0.0.0.0:443` for HTTPS.
- **IP changed after reboot:** reserve the OpenStick's IP in your router, or
  re-run `sudo ./setup.sh --update --ip <new-ip>`.
- **HEN 2.1.3 update offered:** do not accept. Keep the bundled HEN 2.1 port.

## Safety and limitations

- Experimental 14.10 chain. Hard power cycles can lead to Safe Mode/reset; back
  up saves first. **Rest Mode is unsupported** — use full power-off.
- No PSN account safety guarantee. Prefer an offline/local profile for
  jailbroken use; keep a real PSN account on a separate clean console.
- FPKG capability is not a license to pirate; use content you own.
- The certificate and core artifacts are provided as-is; this is an unofficial
  integration, not an upstream Kraken or AniketosHEN release.

## Credits

See [CREDITS.md](CREDITS.md). Upstream PC testing was retired in Kraken
`testing` commit `1d9edf2`; this project carries a local PC-host integration on
top of the unchanged `7a8524f` chain code, with P3 kstuff + HEN.

## Maintainers

See [MAINTAINING.md](MAINTAINING.md) for how the core is refreshed and released.
