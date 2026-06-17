# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 1.0.x   | ✅ Yes    |

---

## Reporting a Vulnerability

If you discover a security vulnerability in this project, **please do not open a public GitHub issue.**

Instead, report it privately by emailing: **smozaar@gmail.com**

Include:
- A description of the vulnerability
- Steps to reproduce
- Potential impact
- Any suggested remediation

You will receive a response within 72 hours. If the issue is confirmed, a patch will be released as quickly as possible.

---

## Security Considerations for Deployment

This project is a portfolio demonstration. Before deploying to production, you **must** address the following:

**API Authentication**
The FastAPI routes are currently open with no authentication. Add JWT tokens or API key middleware before any public deployment.

**Environment Variables**
Never commit your `.env` file. The `.gitignore` already excludes it. Use environment variable managers (AWS Secrets Manager, HashiCorp Vault, etc.) in production.

**Slack Webhook Verification**
The current `/slack/webhook` route does not verify Slack's request signature. In production, verify the `X-Slack-Signature` header using your `SLACK_SIGNING_SECRET` to prevent spoofed requests.

**Database Security**
If using PostgreSQL, ensure:
- The database is not publicly exposed
- Credentials use least-privilege access
- Connections use SSL/TLS

**API Rate Limiting**
Add rate limiting to `/kyc/start` to prevent abuse. FastAPI middleware like `slowapi` works well for this.

**Input Sanitization**
The `documents` field in `/kyc/start` accepts raw strings that get passed to Claude. Validate and sanitize inputs before sending to the LLM to prevent prompt injection attacks.
