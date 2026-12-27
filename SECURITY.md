# Operations and security

## Review environments

Use separate databases, storage and credentials for development, review and production. A password-only local review must stay on loopback with synthetic data. Disable all live messaging and provider connections for review. Do not publish a local development server or share a file containing multiple role passwords.

## Access and configuration

- Keep secrets in an approved secret store. The [environment template](.env.example) documents names and safe off states. Never check in actual dotenv files, backup archives, signing material, document uploads, exported ledgers or screenshots of user credentials.
- Serve a production install over HTTPS. Set the exact origin and preserve secure cookies. Enroll administrators and finance users in MFA. Protect the MFA encryption key separately from the database. Verify recovery on a test account before rollout.
- Use explicit company memberships and least privilege. Test revocation while a session is active. Recheck tenant and role at every write and before resuming a delegated job.
- For external language interpretation, review contractual terms, data handling and permitted company IDs first. For quotation polling use a dedicated read-only mailbox. Keep outbound delivery off until tenant allowlists, test recipients, consent and retry behavior are verified.
- Review [production overrides](deploy/compose.production.yaml) and [reverse proxy settings](deploy/Caddyfile) alongside [Compose](compose.yaml). Confirm how API and worker settings propagate. Test readiness and verify that the intended network boundaries are enforced before exposing any service.

## Recovery and incident response

1. Document the deployment version, migration revision, object-storage location, encryption key owner and last verified backup. Keep independent copies of data and documents. Restrict access to keys and archives.
2. Restore into an isolated destination with outbound connections disabled. Verify database totals, document hashes, pending jobs, session handling and audit history before any cutover. Keep the source intact. Measure recovery time and the gap since the last restorable record.
3. For unexplained writes, stop affected automation and delivery, preserve evidence and identify the company and time range. Revoke compromised sessions and credentials through authorized administration. Reconcile queued messages and financial events before restarting.
4. Report issues privately to the operator. Provide redacted reproduction steps, role, version and impact. Never send tokens, passwords, recovery codes or raw customer data. Assign an incident owner and private reporting contact before external launch.

A local restore exercise covers only the tested environment. Independent security review, restore drills, access reviews and operational sign-off remain release requirements.

## Production attachment scanning

Build the backend from the repository root. The production Compose overlay gives FreshClam write access to its own signature volume and mounts that volume read-only for the API. Monitor the signature_updates service. A missing main database or daily signature file older than three days makes its health check fail. Treat an unhealthy updater as a release blocker. The API returns an error when scanning fails. The health check alone does not disable uploads on a stale database.

Run the following offline smoke test with a disposable signature directory. It uses a local, harmless marker. The command requires an existing image and never mounts actual signatures.

```sh
docker build -f backend/Dockerfile -t lubriflow-grant-check:local .
docker run --rm -i --pull never --network none --cap-drop=ALL \
  --tmpfs /var/lib/clamav:uid=10001,gid=10001,mode=0700 \
  lubriflow-grant-check:local .venv/bin/python - < scripts/check_scanner.py
```

Confirm the actual engine patch level, update health, scan latency and memory consumption on the deployment host. A fresh installation needs outbound access for the initial databases. Do not enable live customer uploads until the full deployment passes acceptance.
