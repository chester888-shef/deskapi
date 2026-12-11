# Trigger eval, iteration v6-secrets

- Model: claude-sonnet-5-5; Claude Code: 2.1.339
- Options: ['default']
- Dates: 2026-12-10 .. 2026-12-10; descriptions fingerprint: 3c98e63492ae
- Runs: 52 valid of 75 expected, 1 failed; cost $4.00
- **INCOMPLETE: 23 runs missing, numbers are provisional**

| Skill | Fired as expected | Missed | False fires | Recall (goal 80%) | Precision strict (goal 90%) | Precision lenient |
|---|---|---|---|---|---|---|
| deskapi-money | 0 | 0 | 0 | n/a | n/a ❌ | n/a ❌ |
| deskapi-migrations | 0 | 0 | 0 | n/a | n/a ❌ | n/a ❌ |
| deskapi-testing | 0 | 0 | 0 | n/a | n/a ❌ | n/a ❌ |
| deskapi-new-endpoint | 0 | 0 | 0 | n/a | n/a ❌ | n/a ❌ |
| deskapi-secrets | 45 | 0 | 0 | 100% | 100% ✅ | 100% ✅ |

## Queries that went wrong

- **deskapi-money**: missed -; false fires -; after also_ok -
- **deskapi-migrations**: missed -; false fires -; after also_ok -
- **deskapi-testing**: missed -; false fires -; after also_ok -
- **deskapi-new-endpoint**: missed -; false fires -; after also_ok -
- **deskapi-secrets**: missed -; false fires -; after also_ok -
