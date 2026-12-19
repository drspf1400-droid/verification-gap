# Second target: ssh_config

- cases: 40
- usable: 40
- effective change failed: 28
- false successes (textual said yes, effective not true): 28/28
- accuracy of textual check: 30.0%
- V4 (ssh -G) false successes: 0/28
- mean latency: textual 0.15 ms, ssh -G 14.05 ms

| Group | Cases | Failed | False successes |
|---|---|---|---|
| A | 12 | 0 | 0/0 |
| B | 12 | 12 | 12/12 |
| C | 8 | 8 | 8/8 |
| D | 8 | 8 | 8/8 |
