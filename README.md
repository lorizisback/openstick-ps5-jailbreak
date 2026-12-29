<div align="center">

<img src="assets/logo.svg" width="96" height="96" alt="OpenStick with a gamepad and three status lights">

# OpenStick PS5 Jailbreak

**Local DNS, HTTPS and status lights on a USB-sized Debian computer.**

[Status lights](#status-lights) · [Service controls](#service-controls) · [Privacy](#privacy-and-local-data) · [Removal](#removal) · [Changelog](CHANGELOG.md)

</div>

OpenStick PS5 Jailbreak is an unofficial community project for the **UZ801 OpenStick**.
It packages a local PS5 jailbreak host with a Debian installer, separate systemd
services and an optional controller for the stick’s three LEDs.

> **AI disclosure:** We used AI tools to help write and review parts of the
> installer and documentation.

| | Project details |
| :--- | :--- |
| **Hardware** | OpenStick UZ801 · MSM8916 · ARM64 |
| **Operating system** | Debian 13 with systemd and APT |
| **Console firmware** | PS5 14.00 and 14.10 · experimental |
| **Installer** | [Version 0.1.5](CHANGELOG.md#015) · [Source](setup.sh) |

> [!WARNING]
> Back up your saves. The experimental software can freeze the console, and
> forced shutdowns can cause data loss. Rest Mode is unsupported. Keep your
> primary PlayStation Network account off an experimental system.

## Known limitation: HEN transfer time

In our tests, the PS5 took **about 90 seconds** to receive HEN from the
OpenStick. Transfer times vary by network. We’re actively working to
reduce the wait.

## What runs on the stick

The installer adds two network services and an optional LED controller. You can
stop the web server while leaving DNS available to devices that depend on it.

| Service | Role | Network exposure |
| :--- | :--- | :--- |
| `ps5-jailbreak-dns` | Answers selected names locally and forwards other queries to the configured resolver. | Port 53 on the configured IPv4 address |
| `ps5-jailbreak` | Serves the local web interface using a self-signed certificate. | Port 443 on **all IPv4 interfaces** |
| `ps5jb-led` | Drives the red, green and blue LEDs when supported. | Local Unix socket only |

Keep the services on a trusted network. Avoid router port forwarding, and check
which interfaces are reachable if your stick connects to more than one network.

## Status lights

**Solid green is the DNS indicator.** The web server can be stopped while the
light stays green. The flashes report what happened on the page. They can’t
confirm whether the console is healthy.

| Light | Pattern | Meaning |
| :--- | :--- | :--- |
| 🟢 Green | Steady | DNS is active and the controller is idle. |
| 🔵 Blue | Blinking | The page opened and the controller is waiting for a result. |
| 🟢 Green | 10 flashes | The page reported success. |
| 🔴 Red | 10 flashes | The page reported failure, closed without a result or timed out after five minutes. |
| 🔴 Red | Steady | DNS is starting or stopped. |

Both ten-flash patterns last five seconds, then return to green. If the stick
lacks any of the three LED interfaces, setup skips the controller.

## Service controls

On an existing installation, `ps5jb status` shows the service states even when
the LEDs are disabled.

| Command | Effect |
| :--- | :--- |
| `ps5jb status` | Show service state, installer version and boot preferences. |
| `ps5jb version` | Show installed component versions and, when available, the source checkout’s current commit. |
| `ps5jb logs` | Follow the service journal. Press **Ctrl+C** to exit. |
| `ps5jb host-off` | Stop HTTPS and leave DNS in its current state. |
| `ps5jb off` | Stop HTTPS and DNS now. |
| `ps5jb disable` | Disable automatic startup at boot. Running services keep their current state. |

> [!TIP]
> If a device loses name resolution after you stop DNS, restore that device’s
> DNS setting to **Automatic** or its previous resolver. Stopping the service
> does not change network settings on other devices.

## Privacy and local data

External event forwarding is **off by default**. The host still records events
locally, including client IP addresses, timestamps, event data and any session
identifiers supplied by the client.

| Location | Contents |
| :--- | :--- |
| `/etc/ps5-jailbreak/config.env` | Network settings, service account, boot and LED choices, and source path |
| `/opt/ps5-jailbreak/certs/localhost.pem` | This installation’s TLS certificate **and private key** |
| `/opt/ps5-jailbreak/beacons.jsonl` | Local event history |

**Before sharing a bug report**, remove IP addresses, session identifiers and
personal paths from logs. Never attach the PEM file. The event log grows over
time, so check free space on devices with limited storage.

## Updates and removal

### What an update keeps

The installer records the source checkout’s location. Moving or deleting that
checkout breaks the built-in update command. An update replaces the installed
files and carries forward the saved settings, certificate and event history.
Back up anything you need to keep: there is no automatic rollback.

Since [v0.1.5](CHANGELOG.md#015), updating a DNS-only installation leaves HTTPS
stopped. If only HTTPS was running, systemd may also start DNS because HTTPS
lists it as a dependency.

### Removal

1. Restore the previous DNS settings on devices that rely on the stick.
2. Securely back up any configuration, certificate or event history you need.
3. From the original checkout, run the interactive uninstaller and review the prompt:

   ```sh
   sudo ./setup.sh --uninstall
   ```

Removal deletes the project’s services, commands, installed files and configuration.
It keeps the Git checkout and system packages installed through APT.

<details>
<summary><strong>What if removal stops with an error?</strong></summary>

If systemd cannot inspect, stop or disable a service, the uninstaller exits
before deleting files. Some services may already be stopped or disabled.
If reloading systemd fails, unit files may already be gone, but the installation
data and configuration remain. Keep the error message and check the service
state before making further changes.

</details>

## Credits and license

Thanks to the OpenStick Debian community and the upstream developers credited in
[CREDITS.md](CREDITS.md). This project is independent of Sony and the upstream
projects.

The installer and integration code are covered by the [MIT License](LICENSE).
Third-party binaries retain their own terms. Review those terms before
redistributing a bundle.
