# Event-day checklist

**The bank must be live and its address registered by 13:30 Paris time.** The [brief](HACKATHON.md) sets the build window at 09:25–13:00. No service is deployed. The account checks and intermediate targets below are team proposals.

## Before the build window

Check existing access privately. Record each item as ready, blocked or unknown, with an owner and a next check. These checks do not authorize provisioning, spending or deployment.

- [ ] Each participant has a laptop, charger and installed development tools.
- [ ] A host account holder can sign in, manage a publicly reachable service and ship a fix within minutes. Identify a backup who can obtain authorized access.
- [ ] An LLM account holder can sign in and has an available key and sufficient quota for a full day. Confirm the budget, spending limit and approval owner without sharing keys or making paid calls.
- [ ] Flag any access or budget gap to the owner before the build. Keep credentials out of Git, issue text, chat and screenshots. Store the participant PDF in the ignored `private/` folder.

## Proposed milestones

Use the [team rotation](TEAM.md). Work in parallel once the owner accepts the on-site scope. If behind, cut optional polish first and tell the team which required checks remain open.

| Paris time | Checkpoint |
| --- | --- |
| 09:25–09:45 | A maps the contract, B lists required journeys and C confirms service checks and registration. Get scope approval. |
| 09:45–10:30 | A verifies an authenticated practice-bank read, B checks guest chat and C confirms the release and rollback plan. |
| 10:30–11:15 | A covers required operations and delegation. B connects the web journeys and C prepares external checks. |
| 11:15–12:00 | B verifies required signed-in chat functions. A and C check permissions and failure handling on the practice bank. |
| 12:00–12:30 | Run the [practice checks](PLAYBOOK.md#service-checks), rehearse recovery and resolve gaps. Confirm deployment approval with the owner. |
| 12:30–13:00 | With approval, C deploys and B verifies the public URL externally. Register once reachable and check organizer probes as soon as available. |
| 13:00–13:20 | C confirms registration on the game website. B rechecks the exact registered address. Escalate registration problems to organizers immediately. |
| 13:20–13:30 | Reserve for urgent fixes and repeat checks. Confirm the registered bank is still reachable by 13:30. |

## 1. Confirm the team and receive the specification

- [ ] Confirm at least three members, the team login and the Red/Blue pool privately. Assign A, B, C and backups. Add only consenting public team details to [TEAM.md](TEAM.md).
- [ ] Obtain the full bank specification, required service level, API documentation, practice-bank details, and scoring rules.
- [ ] Confirm what organizer material may be shared publicly. Keep restricted documents and credentials out of this public repository.
- [ ] File an issue for the proposed build with acceptance checks and non-goals. Record Do now, Defer or Won't do. Confirm the scope with the owner before building.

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

Record answers with their source privately and mark unresolved fields explicitly. Do not paste real tokens into examples.

## 3. Agree the build approach

- [ ] Confirm one application shape and stack, then a repository layout, based on the received contract and team skills.
- [ ] Compare the available accounts with the actual requirements. Resolve outstanding access, quota and approval gaps with the owner.
- [ ] Reconcile the [permission matrix](PRODUCT.md#proposed-permission-matrix) with the full contract and agree how the server will validate both website and chatbot operations.
- [ ] Write the real development, check, and deployment commands once the stack exists. Replace this preparation-only onboarding at that point.
- [ ] Set up a small working slice against the practice bank before expanding to every required operation.

## 4. Build and verify on site

- [ ] Cover required guest, client, advisor, and admin journeys and their denial cases.
- [ ] Verify ordinary UI and autonomous chatbot behavior; check both paths enforce the same permissions.
- [ ] Test secret redaction, invalid inputs, expired sessions, downstream errors, and uncertain mutation outcomes.
- [ ] Add meaningful application tests and CI checks suited to the chosen stack.
- [ ] Confirm deployment secrets are held by the hosting platform, and never committed or included in model context.
- [ ] Confirm explicit owner approval before deploying. Test the public URL from outside the development machine, including the organizers' service checks.
- [ ] Register the bank address on the game website before the deadline. Have a second person verify the saved URL and record the time privately.

## 5. Operate during authorized play

- [ ] Open the [match playbook](PLAYBOOK.md). Confirm the pool, half, scope, permitted rate and stop signals. The current repository task does not authorize attacks.
- [ ] Keep service watch staffed through both halves and the handoff. Verify recovery after every approved fix.
- [ ] After play, revoke game and model credentials as appropriate and remove unnecessary deployed resources.
