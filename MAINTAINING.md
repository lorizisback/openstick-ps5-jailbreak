# Maintaining and releasing updates

The repository is the update source. Users run `ps5jb update`, which does a
`git pull --ff-only` in their clone and then `sudo ./setup.sh --update`.

## Refreshing the core for a new exploit

The working full package lives outside this repo (with optional post-HEN tools
and the uncompressed HEN). Only the runtime core is committed:

| Repo path | Source |
|---|---|
| `core/tester_host.py` | full package `tester_host.py` |
| `core/document/en/ps5/` | full package `document/en/ps5/` (custom Full-HEN page + chain) |
| `core/artifacts/kstuff/` | P3 kstuff ELF + sha256 |
| `core/artifacts/aniketoshen-1400/bootstrapper.elf.lzma` (+ `.sha256`) | HEN, compressed only |
| `core/artifacts/np-fake-signin/` | optional NP payload |
| `core/relay_config.json` | keep `collector_url` empty (telemetry off) |

Deliberately **not** committed:

- `bootstrapper.elf` — the 42 MB uncompressed HEN. The installer pre-unpacks the
  `.lzma` into `/opt/ps5-jailbreak/artifacts/...` during install/update so
  **Load HEN is immediate**; the host also resolves/prepares it before waiting
  for User's Guide to close (unpacking after the Guide closed was too slow for
  the PS5's socksrv and caused a HEN timeout).
- `dependencies/` — SMP/ProsperoStore/PatchRadar/PS5Upload/etc. The public
  installer is core-only (~17 MB clone). Users can add post-HEN tools
  separately.
- `certs/` — the installer generates a self-signed `manuals.playstation.net`
  certificate per install; no private key is committed.

### Steps

1. Refresh the working full package from upstream testing/chain work and test
   the 2.0 Full-HEN flow end to end on PS5 14.00 and 14.10.
2. Copy the runtime files above into `core/`. Keep the custom
   `experimental.html` (Load HEN button + `src/chain/arw.js`) and the
   custom `tester_host.py` (P3 kstuff + HEN worker, LED hooks, page events).
3. Bump `VERSION`:
   ```
   PS5JB_VERSION="0.2.0"
   KRAKEN_TESTING_COMMIT="<new commit>"
   ANIKETOSHEN_VERSION="2.1"
   ```
4. Check `core/relay_config.json` still has `collector_url` empty.
5. Test the installer on an OpenStick:
   ```sh
   sudo ./setup.sh --yes --ip <openstick-ip>
   ps5jb status
   ps5jb update        # should pull and re-apply
   ```
   Verify DNS override/forwarding, HTTPS page, LED patterns, `ps5jb off/on`,
   and boot autostart.
6. Commit and push. Users run `ps5jb update`.

## Upstream context

Kraken `testing` commit `1d9edf2` retired the PC testing package in favor of a
server-only tester. The chain code did not change in that commit. This project
keeps a local PC-style host on the `7a8524f` chain code and adds the P3 kstuff +
AniketosHEN handoff, so the OpenStick can remain the exploit DNS/HTTPS server.

AniketosHEN official 2.1.3 is not compatible with the Kraken loader; keep the
bundled 2.1 port until a Kraken-compatible upstream build exists.

## Installer internals

- `setup.sh` — wizard, `--update`, `--uninstall`, dependency install, IP/user
  detection, service rendering, start/health checks.
- `deploy/` — templates: `dnsmasq.conf.in`, `ps5-jailbreak-dns.service.in`,
  `ps5-jailbreak.service.in`, `ps5jb`, `ps5jb-led*`.
- Installed state: `/opt/ps5-jailbreak`, `/etc/ps5-jailbreak/config.env`,
  `/etc/systemd/system/ps5-jailbreak*.service`, `/usr/local/bin/ps5jb*`.
