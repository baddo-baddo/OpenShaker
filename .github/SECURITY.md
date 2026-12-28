# Security policy

## Supported versions

Security fixes ship in the latest release. Update to the newest release before testing a report.

## Reporting a vulnerability

**Do not open a public issue** for a security vulnerability. Use GitHub's private reporting form instead:
**[Report a vulnerability](https://github.com/baddo-baddo/OpenShaker/security/advisories/new)**.
Include the OpenShaker version, impact and reproduction steps.

Expect an initial response within 7 days. You will be credited in the advisory unless you prefer to stay anonymous.

## Attack surface summary

- **Localhost listeners by default.** OpenShaker binds UDP `127.0.0.1:5555` (Forza) and `127.0.0.1:4444` (BeamNG.drive) unless you set **Forza listen address** to `0.0.0.0` for an Xbox or another PC. It reads Assetto Corsa shared memory locally, connects to Trackmania's Data Sender on TCP `127.0.0.1:28765`, and uses TCP `127.0.0.1:49731` as its single-instance lock.
- **Network traffic.** OpenShaker's only outbound connection is an unauthenticated HTTPS `GET` to `api.github.com` for the latest release check (30 seconds after startup, then daily, with 10 m / 1 h / 4 h backoff on network failure). **Advanced... > Check for updates** (or `OPENSHAKER_OFFLINE=1`) disables all network requests. **Send feedback** opens the GitHub issue page in your default browser.
- **Installer verification.** Nothing downloads until you click **Update now** (or opt into **Install updates automatically**, which waits for 5 minutes of idle telemetry with no game process running and the window closed). Downloads accept only HTTPS GitHub hosts on every redirect, verify both byte size and GitHub's release asset `sha256` digest before and immediately prior to execution, and delete mismatches without running them. Because the installer is not code-signed, the SHA-256 check protects against corrupted or tampered transfers rather than a compromised GitHub account.
- **Per-user install.** Installs without administrator privileges to `%LOCALAPPDATA%\Programs\OpenShaker` and writes settings and logs under `%APPDATA%\OpenShaker`.
