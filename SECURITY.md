# Security Policy

## Supported versions

Security fixes go into the latest release. Please update before reporting, because the problem may already be fixed.

| Version | Supported |
|---|---|
| 1.3.x | Yes |
| Older | No |

## Reporting a vulnerability

Please report privately through [GitHub Security Advisories](https://github.com/lidge-jun/opengame/security/advisories/new). Do not open a public issue for a vulnerability.

Include the OpenGame version (`opengame --version`), your operating system, the steps to reproduce, and what an attacker could do. Remove API keys and personal paths from any logs you attach.

## What OpenGame does on your machine

- `opengame setup`, `update` and `uninstall` write to `~/.local/share/opengame` (or `$XDG_DATA_HOME/opengame`), `~/.local/bin/opengame`, and the skill folder of each client you choose. Folders created by OpenGame contain `.opengame-managed.json`. Without `--force`, OpenGame refuses to replace a path it did not create. Uninstall never deletes one.
- `install.sh` downloads the repository with git when it is piped from the network. Set `OPENGAME_REF` to a tag or commit to pin what you install.
- `opengame doctor` checks whether some API key environment variables are set. It never prints or stores their values.
- `opengame verify` starts a local headless browser and a temporary server on `127.0.0.1`, then runs the game you point it at. Only verify projects you trust.

## In scope

- Deleting or overwriting files outside the paths listed above
- Running code from an untrusted location during install, update or uninstall
- Leaking API key values
- Reading or writing outside the project folder in `init`, `lint` or `verify`

Vulnerabilities in game engines, browsers or npm packages should be reported to those projects.
