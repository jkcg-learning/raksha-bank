# Security

Raksha Bank has a locally runnable bank and chatbot integration; no public deployment exists. See [VERIFICATION.md](docs/VERIFICATION.md) for completed and pending checks. Report issues privately; the master bank intentionally leaves internal authorization to this application.

## Report a vulnerability privately

Use [GitHub private vulnerability reporting](https://github.com/jkcg-learning/raksha-bank/security/advisories/new) for this repository. Do not disclose a token, working exploit against another team, account credentials, or private user data in a public issue or pull request. Provide sanitized reproduction details and affected commit references.

If the private reporting form is unavailable, contact the repository owner through your existing private team channel and request a secure reporting route. No email address or response-time commitment has been established.

## Implementation expectations

- Keep master-bank tokens and model keys on the server, separated by authenticated identity and never exposed to the model or browser.
- Enforce account ownership, current roles, and operation validation outside the LLM.
- Treat retrieved text, chat messages, model outputs, and tool arguments as untrusted input.
- Redact credentials and avoid retaining personal data or full chat transcripts by default.
- Confirm master-bank mutation and retry semantics before executing transfers or scheduled-operation changes.
- Keep the web headers in `frontend/nginx.conf.template`: CSP, `X-Frame-Options: DENY`, `nosniff`, `no-referrer`, HSTS, `Permissions-Policy` and `Cross-Origin-Opener-Policy`. The API refuses a non-numeric or oversized `Content-Length` with 413 rather than a server error.
- Rotate or revoke exposed credentials immediately through the provider or organizers; removing a file does not erase Git history.

Refer to the [event-day checklist](docs/EVENT_DAY.md) for missing contracts and the [brief summary](docs/HACKATHON.md) for authorized play boundaries. Repository access does not grant permission to test a live service or attack organizer infrastructure.
