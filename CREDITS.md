# Credits

This repository is an unofficial OpenStick integration and installer. The
exploit, HEN, and payload artifacts come from these projects:

- **Kraken** by MotoSquid — Galberik 2.0 testing chain (commit `7a8524f`),
  experimental page, P3 kstuff integration. https://github.com/MotoSquid/PS5-Kraken-Jailbreak
- **AniketosHEN** by Andrew-dll — AniketosHEN 2.1 (Kraken-compatible port) and
  the `/system_tmp` fix. https://github.com/Andrew-dll/AniketosHEN_2.0
- **kstuff-ng** — P3 no-TF FPKG patch artifact.
- **NP Fake Sign-in** v1.4 by earthonion (local rebuild included from Kraken
  `main`; optional payload for offline account activation / Remote Play).
- **OpenStick / UZ801 Debian** community for the hardware, Debian image, and
  LED interface.

The installer, split-DNS setup, systemd services, `ps5jb` controls, and LED
state machine in this repository were written for this project.

Third-party artifacts retain their upstream terms. Do not assume this
repository's MIT license applies to those binaries.
