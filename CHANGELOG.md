# Changelog

## 0.1.6
- Refresh README with the OpenStick logo, AI disclosure, and documented HEN
  transfer-time limitation.
- Install the README `assets/` directory alongside the docs so the logo renders
  in `/opt/ps5-jailbreak`.
- Refresh the full local dependency bundle: PatchRadar 01.000.008, KrakenMount
  0.6.5, PS5Upload 14.0.21. No chain/HEN/SMP changes.

## 0.1.5
- Harden `setup.sh`:
  - preserve the original argument array through automatic `sudo` elevation
  - reject conflicting `--update` / `--uninstall` modes in either order
  - track DNS and HTTPS separately during `--update` so a DNS-only update does
    not start HTTPS
  - safer `--uninstall`: inspect units first, skip missing inactive units,
    abort before deleting files on inspection/stop/disable failure, and require
    a successful `systemctl daemon-reload` before removing installation data
- Full live uninstall/reinstall validated on the OpenStick.

## 0.1.4
- Correct supported firmware copy to PS5 14.00 and 14.10.
- Remove unrelated `led-test` copy from setup messages and docs.

## 0.1.3
- Raise the HEN bootstrapper send timeout from 60 s to 300 s. The 43 MB
  uncompressed HEN over the OpenStick's Wi-Fi can exceed 60 s, which aborted the
  transfer after P3 kstuff had already patched SceShellUI.

## 0.1.2
- Fix `setup.sh --update` using the old installed version in its summary/config: the repo
  `VERSION` is now retained for the update target while the installed version is
  recorded separately.

## 0.1.1
- Harden the P3 kstuff send: allow up to 10 s for `sendall` instead of 0.5 s.
  The 0.5 s timeout could abort right after User's Guide closed.
- Pre-unpack the LZMA HEN during install/update and resolve it before waiting for
  User's Guide to close, so Load HEN is not delayed by a multi-second unpack.

## 0.1.0
- Initial public installer: split DNS, HTTPS exploit host, P3 kstuff + HEN
  handoff, optional autostart, optional status LEDs, `ps5jb` controls,
  `ps5jb update`, uninstall, and core-only bundle.
