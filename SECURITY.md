# Security

Never commit `user_data/settings.json` or any file containing an API key.
The default `.gitignore` excludes this directory.

The code runner is intended for trusted local code. It is not a hardened
container or multi-user sandbox. Do not expose this application directly to
the public internet.

To report a vulnerability, open a GitHub issue without including secrets or
private code.
