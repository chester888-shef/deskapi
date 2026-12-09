# Trigger eval, iteration v1

- Model: claude-sonnet-5-5; Claude Code: 2.1.339
- Options: ['default']
- Dates: 2026-12-09 .. 2026-12-09; descriptions fingerprint: bdc137cbca48
- Runs: 300 valid of 300 expected, 0 failed; cost $29.59

| Skill | Fired as expected | Missed | False fires | Recall (goal 80%) | Precision strict (goal 90%) | Precision lenient |
|---|---|---|---|---|---|---|
| deskapi-money | 44 | 4 | 6 | 92% | 88% ❌ | 98% ✅ |
| deskapi-migrations | 41 | 4 | 5 | 91% | 89% ❌ | 95% ✅ |
| deskapi-testing | 34 | 11 | 3 | 76% | 92% ❌ | 92% ❌ |
| deskapi-new-endpoint | 38 | 7 | 9 | 84% | 81% ❌ | 86% ❌ |

## Queries that went wrong

- **deskapi-money**: missed ['money-04', 'money-12']; false fires ['endpoint-04', 'testing-10', 'testing-15']; after also_ok ['endpoint-04']
- **deskapi-migrations**: missed ['migrations-03', 'migrations-07']; false fires ['money-01', 'money-07', 'money-11']; after also_ok ['money-01', 'money-11']
- **deskapi-testing**: missed ['testing-07', 'testing-11', 'testing-12', 'testing-13']; false fires ['money-07', 'nm-endpoint-01']; after also_ok ['money-07', 'nm-endpoint-01']
- **deskapi-new-endpoint**: missed ['endpoint-07', 'endpoint-10', 'endpoint-15']; false fires ['migrations-01', 'money-07', 'money-13']; after also_ok ['migrations-01', 'money-07']
