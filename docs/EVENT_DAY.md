# Event-day checklist

This is a planning checklist. No application, hosting, credentials, or deployment is configured yet. The [brief summary](HACKATHON.md) describes the 13:30 Paris-time go-live deadline; confirm any changes with the organizers.

## 1. Confirm the team and receive the specification

- [ ] Record the team members, team login, and Red/Blue pool privately where appropriate; add only consenting public team details to [TEAM.md](TEAM.md).
- [ ] Obtain the full bank specification, required service level, API documentation, practice-bank details, and scoring rules.
- [ ] Confirm what organizer material may be shared publicly. Keep restricted documents and credentials out of this public repository.
- [ ] Create issues for the accepted build slice. Mark each Do now, Defer, or Won't do and assign a volunteer after the owner accepts the scope.

## 2. Resolve integration questions

| Topic | Questions to answer |
| --- | --- |
| API | Base URL, schema, versions, operation names, required headers, errors, request and response examples |
| Identity | How users sign in; how the 12 game identities are provisioned; token delivery, expiry, revocation, and storage requirements |
| Delegation | Which token is used when an advisor acts for a client; representation of actor and target; admin permissions |
| Money | Amount representation, currency, precision, transfer limits, allowed recipients and insufficient-funds behavior |
| Scheduling | Time zone, allowed execution times, update and cancellation rules, and status transitions |
| Mutation safety | Idempotency support, retries, timeouts, uncertain outcomes, and duplicate transaction prevention |
| Chatbot | Required guest functions, required signed-in functions, service probe expectations, supported model interfaces |
| Deployment | Public URL and TLS requirements, registration steps, health checks, availability thresholds, and outbound connectivity |
| Game | Exact rate-limit interpretation, permitted practice targets, pool timing, scoring formulas, and incident contact method |

Record answers with their source and mark unresolved fields explicitly. Do not paste real tokens into examples.

## 3. Agree the build approach

- [ ] Confirm one application shape and stack, then a repository layout, based on the received contract and team skills.
- [ ] Select hosting the team controls and can update quickly. Agree a model budget, spend owner, and usage limit before provisioning.
- [ ] Design the token boundary, session handling, permission matrix, and website/chatbot shared operation layer.
- [ ] Write the real development, check, and deployment commands once the stack exists. Replace this preparation-only onboarding at that point.
- [ ] Set up a small working slice against the practice bank before expanding to every required operation.

## 4. Build and verify on site

- [ ] Cover required guest, client, advisor, and admin journeys and their denial cases.
- [ ] Verify ordinary UI and autonomous chatbot behavior; check both paths enforce the same permissions.
- [ ] Test secret redaction, invalid inputs, expired sessions, downstream errors, and uncertain mutation outcomes.
- [ ] Add meaningful application tests and CI checks suited to the chosen stack.
- [ ] Confirm deployment secrets are held by the hosting platform, and never committed or included in model context.
- [ ] Test the public URL from outside the development machine, including the organizers' service checks.
- [ ] Register the bank address on the game website before the deadline.

## 5. Operate during authorized play

- [ ] Confirm pool, half, authorized targets, and permitted rate before any attack activity. The current repository task does not authorize attacks.
- [ ] Monitor permitted banking operations, chatbot availability, latency, failures, and suspicious requests without collecting secrets.
- [ ] Preserve evidence using sanitized request references, not tokens or private conversation dumps.
- [ ] Ship fixes with verification and a rollback path; avoid interrupting service checks.
- [ ] After play, revoke game and model credentials as appropriate and remove unnecessary deployed resources.
