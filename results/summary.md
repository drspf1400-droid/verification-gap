# Verification Gap - summary

- cases: 140
- usable after `sshd -T`: 137
- rejected by the oracle: 3
- naive remediation left the effective setting unchanged: 37

## Verification methods

| Method | False-success (95% CI) | False-failure | Accuracy | Mean latency |
|---|---|---|---|---|
| V1 first-match text | 37/37 (100.0%, 90.6-100.0%) | 0/100 (0.0%) | 73.0% | 0.10 ms |
| V2 last-match text | 37/37 (100.0%, 90.6-100.0%) | 0/100 (0.0%) | 73.0% | 0.09 ms |
| V3 syntax only (sshd -t) | 37/37 (100.0%, 90.6-100.0%) | 0/100 (0.0%) | 73.0% | 12.86 ms |
| V4 effective state (sshd -T) | 0/37 (0.0%, 0.0-9.4%) | 0/100 (0.0%) | 100.0% | 13.60 ms |

## By corpus group

| Group | Cases | Rejected by oracle | Usable | Effective change failed | V1 false-success |
|---|---|---|---|---|---|
| A | 40 | 0 | 40 | 0 | 0/0 |
| B | 40 | 0 | 40 | 32 | 32/32 |
| C | 20 | 0 | 20 | 5 | 5/5 |
| D | 40 | 3 | 37 | 0 | 0/0 |

## By failure class

| Failure class | Cases | Effective change failed | Naive verification said OK |
|---|---|---|---|
| Include precedence | 28 | 26 | 26 |
| Match shadowing | 13 | 11 | 11 |
| Duplicate directives | 13 | 0 | 0 |
| Formatting variations | 17 | 0 | 0 |
| Control (no trap) | 29 | 0 | 0 |
| Real-world sample | 37 | 0 | 0 |

### Raw corpus templates

| Corpus template | Cases | Effective change failed | Naive verification said OK |
|---|---|---|---|
| absent | 4 | 0 | 0 |
| commented_indented | 1 | 0 | 0 |
| commented_only | 4 | 0 | 0 |
| commented_then_include | 8 | 8 | 8 |
| crlf | 1 | 0 | 0 |
| deprecated_alias | 1 | 0 | 0 |
| dropin_nonconf | 1 | 1 | 1 |
| duplicate_conflict | 1 | 0 | 0 |
| duplicate_main | 8 | 0 | 0 |
| duplicate_yes | 4 | 0 | 0 |
| include_after | 1 | 0 | 0 |
| include_and_match | 8 | 8 | 8 |
| include_inside_match | 1 | 1 | 1 |
| include_missing | 1 | 0 | 0 |
| include_precedence | 8 | 8 | 8 |
| include_two_files | 1 | 1 | 1 |
| inline_comment | 5 | 0 | 0 |
| leading_space | 1 | 0 | 0 |
| legacy_without_password | 4 | 0 | 0 |
| match_all_last | 1 | 0 | 0 |
| match_multi_criteria | 1 | 1 | 1 |
| mid_file | 4 | 0 | 0 |
| multi_space | 1 | 0 | 0 |
| no_then_match_yes | 1 | 0 | 0 |
| no_trailing_newline | 1 | 0 | 0 |
| noise | 1 | 0 | 0 |
| plain_no | 4 | 0 | 0 |
| plain_yes | 4 | 0 | 0 |
| prohibit | 4 | 0 | 0 |
| quoted_value | 1 | 0 | 0 |
| real_world | 37 | 0 | 0 |
| tab_match_body | 1 | 1 | 1 |
| tab_separated | 4 | 0 | 0 |
| trailing_match | 8 | 8 | 8 |
| uppercase_value | 1 | 0 | 0 |

## Guarded remediation (proposed)

- cases: 140
- silent successes: 0
- fail-closed refusals: 3

## Cases rejected by the oracle

- D05: Unsupported KEX algorithm "mlkem768x25519-sha256"
- D14: Unsupported KEX algorithm "mlkem768nistp256-sha256"
- D39: /tmp/vg-s0yeom54/D/D39/sshd_config line 2: bad ListenAddress syntax
