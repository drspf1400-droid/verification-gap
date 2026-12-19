# The Verification Gap

Repository: https://github.com/drspf1400-droid/verification-gap
Archived artifact: https://doi.org/10.5281/zenodo.25415473

A reproducible experiment measuring whether post-remediation **verification**
in a policy-governed hardening pipeline actually confirms that the *effective*
configuration changed.

Companion artifact for the paper:

> **Verified or Assumed? Measuring the Soundness of Post-Remediation
> Verification in Policy-Governed Cloud Hardening**

## The claim under test

An automated remediation pipeline reports `verification passed` when it can
find, in the configuration text, a line saying the directive has the desired
value. But `sshd_config` is not a flat key-value file: `Include` and `Match`
change which line wins, and `sshd` applies the **first** value it obtains.

So a textual check can succeed while the daemon's effective configuration is
unchanged. This artifact measures how often that happens.

## Result

140 cases (100 generated + 40 real-world), 3 rejected by the oracle,
137 usable, 4 verification strategies, ground truth from `sshd -T`:

| Method | False-success (95% CI) | False-failure | Accuracy | Mean latency |
|---|---|---|---|---|
| V1 first-match text | 37/37 (100.0%, 90.6–100) | 0/100 | 73.0% | 0.10 ms |
| V2 last-match text | 37/37 (100.0%, 90.6–100) | 0/100 | 73.0% | 0.09 ms |
| V3 syntax only (`sshd -t`) | 37/37 (100.0%, 90.6–100) | 0/100 | 73.0% | 12.9 ms |
| V4 effective state (`sshd -T`) | 0/37 (0.0%, 0–9.4) | 0/100 | 100.0% | 13.6 ms |

By failure class:

| Failure class | Cases | Effective change failed | Naive verification said OK |
|---|---|---|---|
| Include precedence | 28 | 26 | 26 |
| Match shadowing | 13 | 11 | 11 |
| Duplicate directives | 13 | 0 | 0 |
| Formatting variations | 17 | 0 | 0 |
| Control (no trap) | 29 | 0 | 0 |
| Real-world sample | 37 | 0 | 0 |

Guarded remediation (apply, verify effective state, roll back on failure):
**0 silent successes, 3 fail-closed refusals** — exactly the three files the
oracle could not parse.

### Second target

The pattern is replicated on OpenSSH client configuration (`ssh_config`) with
`ssh -G` as the oracle, directive `StrictHostKeyChecking`:

| Group | Cases | Effective change failed | Textual false-success |
|---|---|---|---|
| A, control | 12 | 0 | 0/0 |
| B, `Include` precedence | 12 | 12 | 12/12 |
| C, `Host` block at end | 8 | 8 | 8/8 |
| D, `Match` block at end | 8 | 8 | 8/8 |
| Total | 40 | 28 | 28/28 |

Textual accuracy 30.0%; `ssh -G` false successes 0/28. Reproduce with
`second-target/generate.py` and `second-target/run.py`.

### What this does and does not show

- It shows that the verification strategy is **unsound by construction**:
  every case in which the effective setting did not change was reported as
  a success.
- It does **not** estimate how often these traps occur in production. The
  generated groups are a test suite, not a sample. The control group exists
  so the effect can be attributed to `Include`/`Match` semantics rather than
  to the edit itself.
- The real-world sample delimits the condition: 4 of 37 usable public files
  use a layered construct, but none carries a conflicting value, so the
  defect does not fire. A file is not a deployment; the conflicting value
  comes from a drop-in.
- Duplicate directives and formatting quirks did **not** break the
  implementation, contrary to our initial hypothesis. The failure is about
  configuration semantics, not string parsing.

### Field evidence

On the stock `sshd_config` shipped by Ubuntu 22.04, the first active
directive is `Include /etc/ssh/sshd_config.d/*.conf`. With a single vendor
drop-in that sets `PermitRootLogin yes`:

```
effective before remediation : yes
verification (textual)       : True
effective after remediation  : yes
silent success               : True
```

`python3 src/field_case.py` reproduces this on any Debian/Ubuntu host without
touching `/etc`.

## Layout

```
corpus/generate.py        deterministic generator for groups A–C
corpus/fetch_real.py      collects group D from public repositories
corpus_real/              the downloaded sample + manifest.json
src/remediate.py          naive remediation, copied in behaviour from the
                          pipeline under study
src/verifiers.py          V1–V4
src/run_experiment.py     applies remediation and records verdicts
src/analyze.py            tables + Wilson intervals
src/guarded_remediate.py  proposed fix (effective-state check + rollback)
src/run_guarded.py        evaluates the fix on the same corpus
src/field_case.py         reproduces the defect on the host's stock config
src/make_figure.py        SVG figures
second-target/            ssh_config replication (generate.py, run.py)
tools/make_png.py         PNG figures for the DOCX
tools/build_docx.py       builds the manuscript DOCX
paper/                    manuscript, figures, cover letter, checklist
results/                  results.csv, summary.md, guarded.csv
```

## Reproduce

Requires Linux and `openssh-server` (uses `sshd -T` as the oracle).

```bash
python3 corpus/fetch_real.py --limit 40   # only to refresh group D
python3 corpus/generate.py
python3 src/run_experiment.py --repeats 3
python3 src/run_guarded.py
python3 src/analyze.py
python3 src/make_figure.py
cd second-target && python3 generate.py && python3 run.py
```

or simply `bash run.sh`. The group D files ship with the artifact, so the
fetch step is optional.

On WSL the same commands work; the corpus and harness can live on the Windows
drive, but the host key must be on the Linux filesystem because `/mnt/c` is
world-writable and `sshd` refuses to load a key with mode 0777.

## Corpus design

| Group | n | Purpose |
|---|---|---|
| A | 40 | realistic configurations without structural traps (control) |
| B | 40 | `Include` precedence, trailing `Match`, both together, duplicates |
| C | 20 | quoting, CRLF, tabs, globs, `Match all`, non-config drop-ins |
| D | 40 | real-world files from public repositories, pinned commits |

Every case is a directory with `sshd_config` (and optional
`sshd_config.d/*.conf`). The token `__CASE_DIR__` is substituted at run time.
Absolute `Include` paths under `/etc/ssh/` are redirected into the sandbox so
the result does not depend on the host's `/etc`.

## Limitations

- One directive per target, two OpenSSH configuration languages, one OS family.
- Ground truth is `sshd -T` / `ssh -G`, not a live authentication attempt, and
  it is version-dependent: 3 real-world files used syntax the test host
  rejected.
- The real-world sample is a convenience sample of public repositories, not a
  sample of deployments.
- Latency numbers are from a single machine and include process startup.

## Licence

Released under the MIT License; see `LICENSE`.

## Citation

If you use this artifact, please cite it using `CITATION.cff` or the archived
Zenodo record. The Concept DOI is the canonical always-latest pointer:

- Concept DOI: https://doi.org/10.5281/zenodo.25415473
- Version v1.0.1 DOI: https://doi.org/10.5281/zenodo.25415474
