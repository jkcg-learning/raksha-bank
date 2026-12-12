# ADR 0001: the hackathon bank foundation

Status: accepted by the owner on 12 December 2026.

Use a responsive React/TypeScript/Tailwind frontend, FastAPI/Python backend, PostgreSQL application store, and Mistral API. Keep frontend, backend, contracts, and deployment configuration together in one repository, with separate running processes. The owner selected MIT with copyright attributed to Raksha Bank team.

This gives the team a clear server-side token boundary and permits UI, API/security tests, and deployment preparation to progress independently. UI and chatbot share the same banking authorization and confirmation logic. The organizer's API remains the source of truth.

A single Next.js application would reduce the number of services, but the owner confirmed the Python backend and separate services. Separate repositories would add coordination overhead during the event. An in-memory credential/session store would lose identities and payment state on restart. A model-controlled payment agent would put authorization and confirmation in an unreliable boundary. These alternatives were rejected for this build.

Consequences: two application builds, a managed or self-operated PostgreSQL process, a stable encryption secret, and same-origin web-to-API routing are required. Hosting and paid provisioning remain owner decisions. The supplied Mistral account currently returns HTTP 402, so live chatbot acceptance remains blocked.
