# Security

Please report vulnerabilities privately via GitHub Security Advisories on this repository
rather than in public issues.

Design principles: parameterised SQLAlchemy queries only; Pydantic validation on every
input; collectors run isolated with an SSRF guard (public IPs only, redirect re-checks)
and no access to internal services or production secrets; user locations are used for a
single calculation and never stored; secrets come from the environment, never the repo.
