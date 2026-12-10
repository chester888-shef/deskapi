# Trigger eval, iteration v4-secrets

- Model: claude-sonnet-5-5; Claude Code: 2.1.339
- Options: ['default']
- Dates: 2026-12-10 .. 2026-12-10; descriptions fingerprint: a065eb84330d
- Runs: 75 valid of 75 expected, 0 failed; cost $6.19

| Skill | Fired as expected | Missed | False fires | Recall (goal 80%) | Precision strict (goal 90%) | Precision lenient |
|---|---|---|---|---|---|---|
| deskapi-money | 0 | 0 | 0 | n/a | n/a ❌ | n/a ❌ |
| deskapi-migrations | 0 | 0 | 0 | n/a | n/a ❌ | n/a ❌ |
| deskapi-testing | 0 | 0 | 3 | n/a | 0% ❌ | 0% ❌ |
| deskapi-new-endpoint | 0 | 0 | 5 | n/a | 0% ❌ | 0% ❌ |
| deskapi-secrets | 35 | 10 | 0 | 78% | 100% ❌ | 100% ❌ |

## Queries that went wrong

- **deskapi-money**: missed -; false fires -; after also_ok -
- **deskapi-migrations**: missed -; false fires -; after also_ok -
- **deskapi-testing**: missed -; false fires ['nm-secrets-04']; after also_ok ['nm-secrets-04']
- **deskapi-new-endpoint**: missed -; false fires ['nm-secrets-06', 'nm-secrets-10']; after also_ok ['nm-secrets-06', 'nm-secrets-10']
- **deskapi-secrets**: missed ['secrets-02', 'secrets-07', 'secrets-10', 'secrets-11', 'secrets-14']; false fires -; after also_ok -
