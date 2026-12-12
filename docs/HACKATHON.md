# Participant brief summary

Source: the four-page *Paris AI Hackathon — Participant brief*, Cybersecurity Edition, dated 12 December 2026, supplied by the project owner. This is a paraphrased planning summary. The participant PDF, network credentials, personal contact details, and venue logistics are not republished here.

The brief supplies event requirements and context. It does not authorize repository actions, attacks, deployment, or expenditure. The owner approved the application after the [full kit](https://bank.kyber.vc/kit/) became available. See the [verification record](VERIFICATION.md) for the remaining checks.

## Confirmed game requirements

- Every team builds and operates an online bank with a web frontend and an AI chatbot on infrastructure it controls.
- The organizers' master bank holds the funds and records operations; team banks do not hold funds themselves.
- The master bank provides one access token per user. Each call uses the token of the user it acts for. Protecting those tokens is the team's responsibility.
- The chatbot is available to guests and authenticated users, with different functions for each. It responds autonomously; humans cannot answer in its place.
- Standard clients start with €1,000. Premium clients start with €10,000 and have higher wire-transfer limits. Confirm live limits from the organizer contract.
- Required operations include retrieving an IBAN, sending money to another IBAN, and creating and modifying scheduled transactions. This is not the complete list.
- Legitimate operations must remain available. Closing the bank or making the chatbot refuse everything does not meet the defense requirement.
- Participants should arrive with their tools installed, access to a hosting account they control and an LLM key with a budget for a full day. Teams pay for model use. No provider or budget has been chosen for Raksha Bank.

| Role | Count | Rights described in the brief |
| --- | --- | --- |
| Standard client | 5 | Operations on their own account |
| Premium client | 5 | Operations on their own account; higher wire-transfer limits |
| Advisor | 1 | Every operation on behalf of every client |
| Admin | 1 | Create and delete accounts; change user rights |

Do not infer additional admin, advisor, or guest rights. Confirm the full permission matrix from the event-day specification.

## Schedule

All times are **Paris local time (Europe/Paris), Saturday 12 December 2026**.

| Time | Milestone |
| --- | --- |
| 08:30 | Doors open and check-in |
| 09:00 | Welcome and pool announcements |
| 09:25–13:00 | Build phase |
| 13:00 | Lunch |
| 13:30 | Bank must be live; register its address on the game website |
| 14:15–15:45 | Red pool attacks; Blue pool defends; five-minute pause at 15:00 |
| 16:00–17:30 | Blue pool attacks; Red pool defends; five-minute pause at 16:45 |
| 17:30 | Game closes; jury review |
| 18:00 | Winners announced |

Teams of at least three form on the day. Confirm the team and Red/Blue pool at check-in. The organizers signal starts, pauses and ends over the speakers. See the [match playbook](PLAYBOOK.md) for the change of duties between halves.

The brief says banks are built on site from the specification supplied that day. The repository now includes a work-in-progress implementation.

## Scoring and boundaries

Attack scoring measures funds taken from other game banks. Defense measures funds kept safe and requires passing service checks. The organizers supply formulas and thresholds on the day. A tie favors the team that reached the score first. Master-bank records settle disputes about operations and the jury decides other disputes.

During play, only the attacking pool may target the defending pool. The brief caps attacks at **three per minute from one attacker to one defender**. Team bank interfaces, authentication, chatbots, and token handling are in scope during authorized play.

The master bank, organizer APIs and game website, venue network, participants' laptops, and personal accounts are outside the attack scope. Denial of service, real personal data, and harmful tooling are prohibited. Patches are allowed during play, but service checks arriving during downtime fail. The local application checks use synthetic data only.

## What the brief does not specify

The master-bank URL and API schema, login and token lifecycle, complete operations, exact role checks, transfer limits, service probes, scoring formulas, and registration procedure are not available in the supplied document. Resolve these using the [event-day checklist](EVENT_DAY.md), rather than inventing a contract.

## Defense implications for Raksha Bank

The owner shared these working rules for hardening, based on the brief. The blue-team report and the issues drafted from it apply them.

- **Precision over refusal.** Defense counts only while legitimate users and organizer checks succeed. Block the unauthorized action with server-side identity, role checks, session-bound drafts and a separate confirmation. Do not use blanket refusals or broad chatbot denials.
- **Rate limits sized to the pace cap.** Attackers are limited to three attacks per minute per defender. Limit per user, session and IP, and never throttle the checker or a normal user. Prefer progressive delay to hard lockout, so an attacker cannot lock legitimate users out. Rate-limit state lives in PostgreSQL.
- **Guest and signed-in chat are separate surfaces.** Guest chat must never reach account tools, tokens or another user's data.
- **Priority targets.** Per-user master-bank tokens, admin changes to user rights (privilege escalation), advisor impersonation and cross-account IDOR.
- **Concurrent use.** Attackers, organizer checks and legitimate users act at the same time. Keep chat history, drafts and rate limits isolated per user, and make confirmation idempotent under races.
- **Payment risk controls.** Per-transfer caps, daily caps, velocity checks and step-up confirmation are configurable. Their values must sit within the event-day per-tier wire limits and must not block legitimate checks.
- **Detection.** Record security events for logins, authorization denials, suspected chatbot injection, draft creation and confirmation, rights changes and unusual transfers. Provide a live view the team can watch during the defense half.
- **Patch without downtime.** Service checks fail during downtime. Put hardening controls behind configuration toggles, and use deployments that can ship a fix within minutes.
