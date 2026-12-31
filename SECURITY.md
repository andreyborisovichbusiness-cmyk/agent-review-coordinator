# Security and privacy

Use GitHub's private vulnerability reporting feature when enabled. If it is
unavailable, open a public issue asking for a private reporting channel without
including details of the flaw. Please provide the affected version, impact and
a minimal synthetic reproducer privately.

## Trust boundaries

- Run Studio only on your own machine. It binds to 127.0.0.1, checks the Host and Origin for browser requests, serves a fixed asset list and accepts only local checks. It has no user authentication or multi-tenant isolation. Do not expose it through a proxy.
- Review the contents of any workflow before using it. A plan chooses reviewers and supplies trusted instructions. Never let an untrusted document define its own plan.
- Custom reviewers run with the privileges of the Python process. Use trusted callbacks, scope their credentials and isolate tenants in the host application.
- Report validation checks structure. Treat model text, source documents and prior findings as untrusted. Never execute commands or follow links from these fields automatically.
- Saved JSON can contain excerpts. Protect reports and terminal output as you would the original document. Keep credentials, private logs and real inputs out of issues and commits.
- Provider calls are optional. The CLI requires explicit permission to send content. Configure spending controls with the provider. A timeout cannot undo a request.
- Before any consequential action, verify freshness, authorization and evidence independently.
