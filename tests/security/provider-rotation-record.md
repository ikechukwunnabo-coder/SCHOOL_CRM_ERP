# Provider Credential Rotation Record

**Status:** template; no rotation is claimed.  
**Secret handling:** never record secrets, full keys, tokens, or webhook secrets in this file.

## Rotation scope

| Provider | Environment | Key/secret family | Current holder | Rotation owner | Result | Evidence |
| --- | --- | --- | --- | --- | --- | --- |
| Flutterwave | staging | public key / secret key / webhook hash | `TBD` | `TBD` | pending | `TBD` |
| Flutterwave | production | public key / secret key / webhook hash | `TBD` | `TBD` | pending | `TBD` |
| Email | production | SMTP account credential | `TBD` | `TBD` | pending | `TBD` |
| SMS | production | API key | `TBD` | `TBD` | pending | `TBD` |

## Checklist

| Done | Step | Evidence |
| --- | --- | --- |
| [ ] | Confirm approved secret manager location and access policy | secret-manager config export with values redacted |
| [ ] | Generate new provider credentials in the provider console | provider console audit excerpt with values redacted |
| [ ] | Update staging/production secret manager entries | redacted change log |
| [ ] | Restart or reload affected services | deploy log excerpt |
| [ ] | Verify payment webhook signature with new secret | sanitized request/response |
| [ ] | Verify email and SMS sends where enabled | sanitized delivery log |
| [ ] | Revoke exposed/old credentials | provider console audit excerpt with values redacted |
| [ ] | Record owner, timestamp, and approval | signed record |

## Completion

Copy to `docs/phase7/evidence/PROVIDER_ROTATION_<YYYY-MM-DD>.md` and record pass/fail, environment, owner, approval, defects, and follow-up actions.
