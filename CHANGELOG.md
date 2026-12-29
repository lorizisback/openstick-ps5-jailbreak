# Changelog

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
