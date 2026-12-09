# Trigger eval, iteration v3

- Model: claude-sonnet-5-5; Claude Code: 2.1.339
- Options: ['default']
- Dates: 2026-12-09 .. 2026-12-09; descriptions fingerprint: 55711e4c2f33
- Runs: 300 valid of 300 expected, 0 failed; cost $28.99

| Skill | Fired as expected | Missed | False fires | Recall (goal 80%) | Precision strict (goal 90%) | Precision lenient |
|---|---|---|---|---|---|---|
| deskapi-money | 48 | 0 | 10 | 100% | 83% ❌ | 92% ✅ |
| deskapi-migrations | 45 | 0 | 5 | 100% | 90% ✅ | 96% ✅ |
| deskapi-testing | 39 | 6 | 3 | 87% | 93% ✅ | 93% ✅ |
| deskapi-new-endpoint | 41 | 4 | 9 | 91% | 82% ❌ | 87% ❌ |

## Queries that went wrong

- **deskapi-money**: missed -; false fires ['nm-endpoint-04', 'testing-06', 'testing-10', 'testing-15']; after also_ok ['nm-endpoint-04', 'testing-06']
- **deskapi-migrations**: missed -; false fires ['money-01', 'money-07', 'money-11']; after also_ok ['money-01', 'money-11']
- **deskapi-testing**: missed ['testing-07', 'testing-11', 'testing-12', 'testing-13']; false fires ['money-07', 'nm-endpoint-01']; after also_ok ['money-07', 'nm-endpoint-01']
- **deskapi-new-endpoint**: missed ['endpoint-07', 'endpoint-10']; false fires ['migrations-01', 'money-07', 'money-13']; after also_ok ['migrations-01', 'money-07']
