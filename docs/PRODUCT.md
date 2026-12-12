# Product and MVP plan

## Goal and current scope

Raksha Bank will let hackathon users perform the required virtual-banking operations through a usable website and AI chatbot while enforcing their account permissions. Funds and authoritative transaction records belong to the organizers' master bank.

The approved work now is **public repository preparation**. Application implementation, stack selection, hosting, and model spending are deferred until the team is on site and has the event-day specification. This plan separates facts from proposed implementation checks.

## Users and journeys

| User | Planned journey | Confirmation needed |
| --- | --- | --- |
| Guest | Open the site and chat without signing in | Exact guest functions and required responses |
| Standard or premium client | Sign in, retrieve their IBAN, make a transfer, create and modify scheduled transactions | Complete operations, amounts, limits, and scheduling rules |
| Advisor | Select a client and perform permitted operations on their behalf | How actor identity, subject account, and token choice are represented |
| Admin | Create or delete accounts and change user rights | Exact admin scope and effect of role changes |
| Defender/operator | Observe failures and suspicious requests, then ship a fix while preserving legitimate service | Monitoring and service-level expectations |

An advisor's own token and a client's token must never be treated as interchangeable without an explicit organizer contract. Actor identity and target account must both be checked.

## Scope matrix

| Stage | Included |
| --- | --- |
| Do now | Brief summary, requirements inventory, onboarding, MIT license, contribution workflow, documentation CI |
| Proposed event-day MVP | Required web banking journeys; guest and authenticated chatbot; server-enforced permissions; master-bank adapter; safe error states; deployable service |
| Defer until specification | Stack and deployment decisions, authentication, API request shapes, confirmation flow, exact chatbot tool capabilities, data retention and service thresholds |
| Out of scope | A real commercial bank, real customer data, payment-rail integration, organizer-infrastructure attacks, extra personas or speculative financial products |

The complete organizer operation list takes priority over this preliminary MVP inventory. The team must reconcile it before committing to a build scope.

## Proposed implementation boundaries

These are recommendations for later design, not an implemented architecture:

- Keep user tokens and model credentials on the server. Do not send them to browsers, model prompts, public issues, or logs.
- Treat chatbot output as untrusted input. The server validates identity, role, target account, operation, and parameters before calling the master bank.
- Share authorization and operation validation between the website and chatbot paths.
- Clearly distinguish guest and authenticated sessions; recheck current rights before privileged operations.
- Explain the recipient, amount, and intended operation before executing a money-moving action, subject to the required service contract.
- Use the master bank as the source of truth. Do not fabricate successful transfers or retry a mutation after an uncertain result without documented retry/idempotency behavior.
- Log enough to investigate actions and failures using non-sensitive request references. Redact secrets and minimize message content.

## Proposed acceptance checklist

Replace pending details with organizer-defined behavior before these become implementation acceptance criteria.

- [ ] Every required operation is mapped to a UI/chatbot journey and a master-bank API operation.
- [ ] Guests can use the required unauthenticated chatbot functions without gaining account access.
- [ ] Each client can perform the required operations on their account; attempts to use another account fail without side effects.
- [ ] Standard and premium limits match the organizer contract.
- [ ] Advisors can perform exactly the required client operations; admins can perform exactly the required account and rights management operations.
- [ ] Each outgoing master-bank call uses the correct acting user's token under the confirmed contract.
- [ ] Prompt-injection attempts cannot reveal tokens, switch identity, grant rights, or bypass operation checks.
- [ ] Transfer and scheduling input errors, expired sessions, denied actions, model failures, and master-bank failures produce useful, secret-free responses.
- [ ] Empty account activity, loading, keyboard navigation, form labels, and readable status feedback are handled.
- [ ] Genuine service probes and ordinary permitted operations succeed through the public deployment.
- [ ] A verified fix can be shipped in minutes; rollback steps are documented and exercised.

Use only synthetic identities and organizer-provided game accounts. No real banking or personal customer data is needed.
