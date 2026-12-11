# Trigger eval, iteration v7

- Model: claude-sonnet-5-5; Claude Code: 2.1.339
- Options: ['default']
- Dates: 2026-12-11 .. 2026-12-11; descriptions fingerprint: a75ddd340592
- Runs: 105 valid of 105 expected, 0 failed; cost $9.75

| Skill | Fired as expected | Missed | False fires | Recall (goal 80%) | Precision strict (goal 90%) | Precision lenient |
|---|---|---|---|---|---|---|
| deskapi-money | 30 | 0 | 0 | 100% | 100% ✅ | 100% ✅ |
| deskapi-migrations | 15 | 0 | 0 | 100% | 100% ✅ | 100% ✅ |
| deskapi-testing | 12 | 0 | 0 | 100% | 100% ✅ | 100% ✅ |
| deskapi-new-endpoint | 24 | 3 | 0 | 89% | 100% ✅ | 100% ✅ |
| deskapi-secrets | 0 | 0 | 0 | n/a | n/a ❌ | n/a ❌ |

## Queries that went wrong

- **deskapi-money**: missed -; false fires -; after also_ok -
- **deskapi-migrations**: missed -; false fires -; after also_ok -
- **deskapi-testing**: missed -; false fires -; after also_ok -
- **deskapi-new-endpoint**: missed ['b-endpoint-02', 'b-endpoint-03', 'b-over-02']; false fires -; after also_ok -
- **deskapi-secrets**: missed -; false fires -; after also_ok -
