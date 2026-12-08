# Security

Report a problem privately through a GitHub security advisory on
[DanielLandi/plugins](https://github.com/DanielLandi/plugins/security/advisories/new), not in a public issue.

The plugin keeps your ElevenLabs and Gemini keys in a file only you can read (`~/.explainer-videos/keys.env`, mode
600) and never prints them. On Windows the file is not given special permissions: it sits in your user folder, which
other accounts on the computer cannot read by default. It calls only the services listed in the repository's `SERVICES.md`, and downloads only
what `doctor` installs (npm packages from the npm registry and Remotion's headless browser) into your install
folder.
