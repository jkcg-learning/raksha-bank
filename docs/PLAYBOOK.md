# Match playbook

**Keep the bank usable through both halves.** Defense points depend on service checks. For attack scoring, the master bank's records decide the result and an earlier score wins a tie.

The [brief](HACKATHON.md) sets the schedule and rules. The duties and checks below are proposals for [A, B and C](TEAM.md). Confirm the team's pool at check-in. Both pools change duties.

| Paris time | Red pool | Blue pool | Five-minute pause |
| --- | --- | --- | --- |
| 14:15–15:45 | Attack | Defend | 15:00 |
| 16:00–17:30 | Defend | Attack | 16:45 |

Follow the organizers' signals. Stop attack activity immediately at a pause or the end of a half. Wait for the official restart. Keep monitoring our service throughout.

## Before the first signal

- **A** confirms pool, permitted scope, scoring rules and the private route to the organizers for disputes. Resolve unclear rules before play.
- **B** records official service thresholds and the last passing check for each required journey. Verify guest and signed-in chat separately.
- **C** confirms the registered address, current release, last verified rollback option and who can approve a release. Check remaining model quota.

Run a two-minute verbal rehearsal during the 13:30–14:15 gap. B calls a simulated pause while a score is pending. A confirms the stop and keeps the result pending. C reports a simulated failed chat check. The team names the investigator, backup and recovery check. Pass when everyone can name their next duty without sending any traffic.

## Attacking half

Keep decisions quick by assigning one coordinator and one independent timekeeper. This plan covers game coordination only. It grants no authorization to test other systems.

1. **A coordinates.** Confirm the active half and the organizer-approved defending pool. Only team banks in that pool are in scope. Exclude organizer systems, the venue network, personal accounts and devices. No denial of service, harmful tooling or real personal data.
2. **B tracks the rules.** The cap is **three attacks per minute from one attacker to one defender**. Confirm how the organizers define an attacker and the counting window. Keep one shared private count across teammates. Anyone can call a stop if timing, counts or scope are uncertain.
3. **B verifies the score.** Record the time and official result promptly. Mark an unconfirmed outcome as pending. Do not count a chatbot response as a score. A takes disputed results to the organizers with a sanitized reference.
4. **C keeps watch.** Report any loss of service or unexpected account change on our bank immediately. Hand off unresolved incidents before switching duties.

## Defending half

**C watches service, A investigates, B independently verifies.** Track successful legitimate operations alongside denials, chatbot response times, downstream failures, quota and official probe results. Compare with the last passing run and organizer thresholds. A rise in denials alone does not establish a breach.

| Signal | First action | Evidence of recovery |
| --- | --- | --- |
| Unexpected account, transfer, schedule or rights change | A checks the authoritative record and current permissions. Contain the affected session or operation as narrowly as possible. | The intended user can still work. The disallowed action has no side effect. Reconcile any earlier change separately. |
| Transfer or schedule request times out | A marks the result uncertain and checks the master-bank record. Avoid replay until the contract makes it safe. | One known outcome, no duplicate and accurate user feedback. |
| Guest or signed-in chat fails or refuses legitimate requests | B identifies which journey failed. C checks service errors, quota and the last change. Keep answers autonomous. | Both chat modes pass their required journeys without human substitution. |
| A release breaks a service check | C coordinates an approved rollback to a verified safe release or a narrow fix. Keep unaffected operations available. | B repeats the failed journey and the service checks externally. |
| Possible credential exposure | Alert the owner privately. Follow the [security guidance](../SECURITY.md) for revocation or rotation and review affected sessions. | Exposed access is invalidated and legitimate access works again. |

## Service checks

Use the practice bank and synthetic identities for state-changing rehearsals. Keep failure and rollback drills on the practice setup. On the public service, run only organizer-approved checks with authorized accounts. Repeat those checks after any change. An unavailable check stays **unverified**.

| Check | Passing result |
| --- | --- |
| External access | Verify the public URL from outside the development machine, then verify the exact saved URL after registration. Check organizer probe results against published thresholds as soon as available. |
| Guest and signed-in chat | A required guest request and a permitted signed-in request both complete autonomously. Guest chat exposes no account data. |
| Banking journeys | Verify IBAN retrieval, transfer, schedule creation and modification plus every added requirement on each mandated interface. Match outcomes to master-bank records. |
| Authorization | Pair a legitimate action with a denied case from the [matrix](PRODUCT.md#proposed-permission-matrix). Verify account isolation, both client tiers, advisor delegation and admin rights. Denials leave state unchanged. |
| Recovery rehearsal | On the practice setup, check expired sessions, model unavailability and an uncertain transaction result. Verify safe feedback, no duplicate and recovery of ordinary service. |
| Release rehearsal | Time a permitted practice fix and rollback. Observe availability throughout and recheck the original issue, a legitimate action and a denied action. Record elapsed time and any missed checks. |

## Handoff and close

At **15:45**, stop the first half. Before **16:00**, A and B exchange the open incident list and score disputes, confirm the new duties and reset the pause reminder. C confirms service watch has continuous coverage. At **17:30**, stop play and refer unresolved disputes to the organizers.

Keep only a minimal private handoff record. Leave tokens, personal data and transcripts out.

| Paris time | Duty | Observed result or sanitized reference | Owner | Next check | Status |
| --- | --- | --- | --- | --- | --- |
| — | — | — | — | — | Pending |
