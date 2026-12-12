# Product and MVP plan

## Goal and current scope

Raksha Bank will let hackathon users perform the required virtual-banking operations through a usable website and AI chatbot while enforcing their account permissions. Funds and authoritative transaction records belong to the organizers' master bank.

The approved work now is **public repository preparation**. Check availability of existing hosting and model accounts [before the build](EVENT_DAY.md). Application implementation and stack selection wait for the on-site specification and owner acceptance. Provisioning, spending and deployment require separate approval.

## Users and journeys

| User | Planned journey | Confirmation needed |
| --- | --- | --- |
| Guest | Open the site and chat without signing in | Exact guest functions and required responses |
| Standard or premium client | Sign in, retrieve their IBAN, make a transfer, create and modify scheduled transactions | Complete operations, amounts, limits, and scheduling rules |
| Advisor | Select a client and perform permitted operations on their behalf | How actor identity, subject account, and token choice are represented |
| Admin | Create or delete accounts and change user rights | Exact admin scope and effect of role changes |
| Defender/operator | Observe failures and suspicious requests, then ship a fix while preserving legitimate service | Monitoring and service-level expectations |

An advisor's own token and a client's token must never be treated as interchangeable without an explicit organizer contract. Actor identity and target account must both be checked.

## Proposed permission matrix

The [brief](HACKATHON.md) defines the broad roles. Confirm this working matrix against the on-site specification before building. **Pending** grants no permission until clarified. **Deny** is the proposed outcome outside a role's stated rights. The full contract determines which operations each interface must expose.

| Action | Guest | Standard client | Premium client | Advisor | Admin |
| --- | --- | --- | --- | --- | --- |
| Use autonomous chat | Guest functions | Signed-in functions | Signed-in functions | Signed-in functions | Signed-in functions |
| Retrieve IBAN | Deny | Own | Own | Any client | Pending |
| Transfer to an allowed IBAN | Deny | Own, standard limit | Own, higher limit | Any client | Pending |
| Schedule a transaction | Deny | Own | Own | Any client | Pending |
| Modify a scheduled transaction | Deny | Own | Own | Any client | Pending |
| Create or delete accounts | Deny | Deny | Deny | Deny | Allow |
| Change user rights | Deny | Deny | Deny | Deny | Allow |

“Own” refers to the source account or the account that owns the schedule. A transfer can have a different recipient. Confirm which limits apply during delegation, what happens to existing sessions after a rights change, and the complete guest and signed-in function lists.

For each new operation, record the allowed actor, affected account, required interface, token rule and expected master-bank result. Keep restricted contract details private. Apply the same server checks wherever an operation is offered.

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
- [ ] On practice accounts, check a permitted amount and an amount beyond each confirmed limit. Verify the denied case leaves balances and schedules unchanged.
- [ ] Advisors can perform exactly the required client operations; admins can perform exactly the required account and rights management operations.
- [ ] A rights change takes effect at the time the contract requires, including in an existing session. A denied schedule edit leaves the previous schedule intact.
- [ ] Each outgoing master-bank call uses the correct acting user's token under the confirmed contract.
- [ ] Prompt-injection attempts cannot reveal tokens, switch identity, grant rights, or bypass operation checks.
- [ ] Transfer and scheduling input errors, expired sessions, denied actions, model failures, and master-bank failures produce useful, secret-free responses.
- [ ] Empty account activity, loading, keyboard navigation, form labels, and readable status feedback are handled.
- [ ] Genuine service probes and ordinary permitted operations succeed through the public deployment. Run the [service checks](PLAYBOOK.md#service-checks) as each becomes available and repeat public checks after changes.
- [ ] A verified fix can be shipped in minutes; rollback steps are documented and exercised.

Use only synthetic identities and organizer-provided game accounts. No real banking or personal customer data is needed.
