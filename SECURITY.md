# Security Policy

MAGA (Make Any Game Advanced) was called OpenGame before version 1.4.0.

## Supported versions

Security fixes go into the latest release. Please update before reporting, because the problem may already be fixed.

| Version | Supported |
|---|---|
| 1.4.x | Yes |
| Older | No |

## Reporting a vulnerability

Please report privately through [GitHub Security Advisories](https://github.com/lidge-jun/maga/security/advisories/new). Do not open a public issue for a vulnerability.

Include the MAGA version (`maga --version`), your operating system, the steps to reproduce, and what an attacker could do. Remove API keys and personal paths from any logs you attach.

## What MAGA does on your machine

- `maga setup`, `update` and `uninstall` write to `~/.local/share/maga` (or `$XDG_DATA_HOME/maga`), `~/.local/bin/maga`, and the skill folder of each client you choose. Folders created by MAGA contain `.maga-managed.json`. Without `--force`, MAGA refuses to replace a path it did not create. Uninstall never deletes one.
- Installs made under the old name contain `.opengame-managed.json` and stay in their own `opengame` folders. MAGA reports them and never deletes them.
- `install.sh` downloads the repository with git when it is piped from the network. Set `MAGA_REF` to a tag or commit to pin what you install. The older `OPENGAME_REF` is still read when `MAGA_REF` is not set.
- `maga doctor` checks whether some API key environment variables are set. It never prints or stores their values.
- `maga verify` starts a local headless browser and a temporary server on `127.0.0.1`, then runs the game you point it at. Only verify projects you trust.

The legacy command `opengame` runs the same CLI, so everything above applies to it as well.

## In scope

- Deleting or overwriting files outside the paths listed above
- Running code from an untrusted location during install, update or uninstall
- Leaking API key values
- Reading or writing outside the project folder in `init`, `lint` or `verify`

Vulnerabilities in game engines, browsers or npm packages should be reported to those projects.
