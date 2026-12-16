# 11. Security

This is a demonstrator, and it is more careful than most: encrypted links, per-vehicle credentials, signed OS updates, account scoping enforced on the server, and read-only AI.
It is **not** production-grade. This chapter lists what protects what, and what is still open.

## 11.1 Assets and threats
| Asset | Threat | Main controls |
|---|---|---|
| Ability to install software on the vehicle | An attacker pushes a malicious update | Updates arrive only through hawkBit with a per-vehicle token; OS bundles must be signed by the project CA; consent on the vehicle |
| Vehicle data | An owner or outsider reads another owner's data | Server-side scoping per request, tokens tied to password hashes, WebSocket filtering |
| Hub administration | Someone signs in as staff from the internet | Staff accounts refused on the public path; admin API only on the Jetson |
| Vehicle bus and controllers | Software changes vehicle behaviour | Listen-only CAN; Modbus client with no write code; AI and OpenSOVD read only; no remote actuation exists |
| Secrets | Leak of passwords, tokens, keys | Files with mode 600; secrets never in git, documents, or the browser; the AI service key is derived, not stored |
| Availability | Flooding, lockout | Login and question rate limits; bounded queues; short queues for the model |

## 11.2 Controls in place
| Area | Control |
|---|---|
| Transport | TLS on the public path (Tailscale Funnel); the vehicle verifies certificates; the optional email link is always TLS with certificate checks |
| Vehicle identity | MQTT user = vehicle id; the broker ACL restricts it to `sdv/fleet/<id>/#`; a separate hawkBit token per vehicle |
| Exposure | Caddy exposes only `/mqtt`, `/DEFAULT/controller`, `/api`, `/ws` and read-only `/v2`; hawkBit management, the registry push, Symphony, the console and the AI are on loopback or the private Docker network |
| Accounts | bcrypt, JWT with password fingerprint, immediate revocation, rate limiting, one-time invitation codes (keyed hash, expiry, attempt limit), no user enumeration on "forgot password" |
| AI | Ticket-bound, read-only tools; fixed vehicle selection; a deterministic refusal for other vehicles; rate and size limits; instructions forbid invented steps |
| Console | Loopback only, host check, escaped output, content-security policy, no secrets in the browser |
| Update signing | Project CA and signing key (RSA 4096); the public Leda example CA was replaced because its private key is public |
| Hygiene | Secrets files readable only by their owner; old code backed up before changes; sudo passwords never typed by the assistant |

## 11.4 What was deliberately not built
General remote actuation of vehicle functions. The only exception is the opt-in companion lock/unlock in Auto mode (decided 10 Dec), with the
limits in 12.9: owner-scoped, off by default, time-limited commands, state from the vehicle's confirmation, and actuation only by the DBW stack.
