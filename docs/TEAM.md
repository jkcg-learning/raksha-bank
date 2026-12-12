# Raksha Bank team

The brief requires at least three people per team. Confirm members and pool at check-in. Keep the roster, login and private contact details out of Git. No teammates have been invited through this setup task.

Initial license attribution is **Raksha Bank team**, as requested by the repository owner. Individual attribution and contribution details can be updated when the team confirms them.

## Proposed three-person rotation

Assign A, B and C privately. These are team duties, separate from the bank's client, advisor and admin identities. Use the same letters in the [event-day checklist](EVENT_DAY.md) and [match playbook](PLAYBOOK.md).

| Lead | Build responsibility | While attacking | While defending | Backup |
| --- | --- | --- | --- | --- |
| A · Banking | Master-bank integration, identity, authorization and transaction outcomes | Coordinate the round and resolve scope questions | Investigate permission or transaction failures | B |
| B · Website and chat | User journeys, autonomous chat and acceptance tests | Call pauses and stops, track limits and official results | Verify legitimate and denied actions independently | C |
| C · Service | Hosting readiness, external checks, release and rollback | Watch our bank and report service changes | Coordinate incidents, monitor service and oversee recovery | A |

Before play, have each backup explain the next check and how to reach the owner. Confirm authorized access individually. Never pass around personal keys. If C needs to work on a fix, explicitly hand service monitoring to A first.

With more people, split monitoring from release work and give one person independent verification. Record each handoff privately with the time, current duty, open risks and next check.

## Join the work

Anyone can read and clone this public repository, open an issue, or submit a pull request from a fork. Follow [CONTRIBUTING.md](../CONTRIBUTING.md). Repository write access is separate from public visibility and must be granted by an owner.

To request access, share your GitHub username with the owner through your existing team channel. Never share passwords or access tokens. Add a person's public name or handle here only with their consent.
