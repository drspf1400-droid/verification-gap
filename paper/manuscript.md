# Verified or Assumed? Measuring the Soundness of Post-Remediation Verification in Policy-Governed Cloud Hardening

**Author:** Sanaz Pashmforoush

**Affiliation:** Department of Computer Engineering, West Tehran Branch, Islamic Azad University, Tehran, Iran

**Corresponding author:** Sanaz Pashmforoush — Email: sanazp1400@iau.ac.ir | ORCID: 0009-0004-1209-1277

## Abstract

Automated remediation is increasingly embedded in cloud security pipelines, yet what "remediation succeeded" means is rarely examined. Many pipelines verify a change by searching the configuration text for the desired directive value. We test whether that establishes that the effective configuration changed. Using `sshd -T` as ground truth, we evaluate four verification strategies on 137 usable cases: a 100-case test suite plus 40 files sampled from public repositories. In all 37 cases in which the effective configuration did not change, the textual check reported success (100%, 95% CI 90.6–100%). Last-match scanning behaves identically, and syntax validation with `sshd -t` is no better for semantic failures, although it rejects the three files the oracle could not parse. The cause is configuration semantics, not string parsing: a control group without structural traps fails nowhere, and duplicate directives and formatting do not break the checker. We replicate the result on OpenSSH client configuration, where 28 of 40 cases failed and all 28 were reported as successes. A real-world sample delimits the condition: layered constructs appear in four of 37 usable files, but none carries a conflicting value. We reproduce that condition on the stock Ubuntu 22.04 configuration, where a single vendor drop-in makes the textual check pass while root login remains enabled. Guarded remediation, which accepts a change only if the effective state changes, removes every silent success and refuses exactly the three unparseable files, at 13.6 ms per verification. We argue that verification should be specified in terms of effective state.

**Keywords:** automated remediation; cloud security; configuration verification; CSPM; configuration semantics; audit evidence

## 1. Introduction

Security operations are moving from advisory tooling toward automation that changes systems. A cloud security posture management (CSPM) scanner finds a misconfiguration, a policy engine decides whether it may be fixed, an operator approves the change, and an executor applies it. The last step in this chain is verification: the pipeline must decide whether the intended change actually took effect. That decision is what turns a sequence of commands into an auditable remediation.

The verification step is usually implemented cheaply. Since the pipeline has just edited a configuration file, it inspects the file and looks for a line that assigns the desired value to the target directive. If the line is present, the finding is marked as remediated, an evidence record is written, and the case is closed. This pattern is attractive: it is fast, deterministic, requires no privileges, and passes unit tests.

It is also unsound in a way that unit tests do not reveal. A configuration file is not a flat key-value store. In `sshd_config`, the first obtained value of a keyword wins, `Include` splices other files into the evaluation order, and `Match` blocks change the scope of everything that follows. A line saying `PermitRootLogin no` can therefore be present, syntactically valid, and entirely ineffective, because an included file earlier in the evaluation order already set the value to `yes`.

This paper measures that gap. We take an executable implementation of the pattern, apply its own remediation algorithm to a 100-case test suite and to 40 configuration files sampled from public repositories, and ask four verification strategies whether the remediation succeeded. The oracle is `sshd -T`, which prints the configuration sshd computes after processing every `Include`, `Match`, and default. We then ask whether a verification strategy based on that same effective state closes the gap at an acceptable cost.

The two samples answer different questions. The test suite, constructed to contain the constructs that make precedence non-trivial, measures whether the verifier can be wrong. The real-world sample measures whether those constructs are present in files that people actually commit, and whether they carry a conflicting value. Separating the two matters: a soundness defect and its prevalence are different claims, and only the first is a property of the verifier.

The paper answers three questions.

**RQ1.** How sound is textual post-remediation verification, in the sense that a reported success implies a change in effective configuration?

**RQ2.** Which configuration features cause it to fail, and which do not?

**RQ3.** Can an effective-state check remove the gap without imposing a cost that would discourage its adoption?

The answers are, in order: it is unsound whenever the configuration has layered precedence; the cause is `Include` and `Match` semantics, not duplicate directives or formatting; and an effective-state check removes all silent successes at a cost of roughly 17 ms per verification in our environment.

The contributions are:

1. A measurement of false-success in post-remediation verification, with confidence intervals, on a published test suite, a sample of 40 real-world configuration files, and a replication on a second configuration language.
2. A taxonomy of failure classes, together with two negative results: duplicate directives and formatting variations do not break the checker.
3. Guarded remediation, a verification strategy that checks effective state, rolls back on failure, and fails closed.
4. An open corpus, harness, and reference implementation, and a field reproduction on a stock distribution configuration.

The remainder of the paper is organized as follows. Section 2 explains how sshd evaluates its configuration and describes the pipeline pattern under study. Section 3 relates the work to configuration-error research, infrastructure as code, CSPM, and audit evidence. Section 4 describes the corpus, the remediation algorithm, the four verification strategies, and the metrics. Section 5 reports results. Section 6 discusses implications, Section 7 examines threats to validity, and Section 8 concludes.

## 2. Background

### 2.1 Remediation as a state transition

A remediation is a transition between two system states: the observed state, in which a control is violated, and the intended state, in which it is satisfied. A pipeline that reports success is asserting that the transition occurred. Two different propositions can be meant by that assertion. The weaker one is that the pipeline issued the commands that are expected to produce the transition. The stronger one is that the system now satisfies the control. Textual verification establishes the first proposition and is often mistaken for the second.

The distinction matters because the consequences of a false success are not confined to the pipeline. The finding is closed, the dashboard turns green, the evidence record enters the audit trail, and the control is treated as satisfied. The error is then invisible until an independent assessment, an incident, or an auditor discovers it.

### 2.2 How sshd evaluates its configuration

`sshd_config` is evaluated as an ordered stream [1]. For most keywords, the first value obtained is the one used; later occurrences are ignored. Two constructs make the order non-trivial.

`Include` reads another file at the point where the directive appears. On Debian and Ubuntu the shipped main file begins, before any other active directive, with `Include /etc/ssh/sshd_config.d/*.conf`. Drop-in files are therefore evaluated before anything in the main file. A value set in a drop-in wins over a value appended to the end of the main file.

`Match` introduces a conditional block. Keywords after a `Match` line apply only when the criteria of that block are satisfied, and the block extends to the next `Match` or to the end of the file. A directive appended to the end of a file that ends with a `Match` block therefore becomes part of that block rather than a global setting.

Both constructs are ordinary and recommended. They are also invisible to a verifier that treats the file as a list of lines. The same pattern appears in other layered configuration systems: `nginx` includes, `sudoers.d`, `systemd` drop-ins, Windows Group Policy, and the merge semantics of cloud identity policies.

### 2.3 Verification strategies in practice

We distinguish four strategies, ordered by increasing semantic depth.

**V1, first-match text.** Scan the file for the first non-comment occurrence of the directive and compare its value. This is the strategy implemented by the pipeline we study.

**V2, last-match text.** Scan for the last occurrence. This is a common repair for V1, on the assumption that later lines override earlier ones.

**V3, syntax validation.** Run the daemon's configuration checker, here `sshd -t`, and treat a zero exit status as success.

**V4, effective-state verification.** Ask the daemon to print the configuration it would actually apply, here `sshd -T`, and compare the resulting value.

V1 and V2 are textual; V3 is syntactic; only V4 is semantic. A fifth strategy, a live behavioural probe, would be stronger still but is expensive and environment-dependent; we discuss it as future work.

### 2.4 The pipeline under study

The pipeline follows a common architecture: collect structured findings from a scanner, prioritise them, attach an advisory analysis, evaluate environment-specific policy, require explicit human approval, execute the remediation, verify it, and emit an evidence record.

Two properties of this architecture are relevant here. First, execution is disabled by default and requires an explicit flag and an actor identity, so the verification step is the component that decides whether a finding is closed. Second, the evidence record is constructed from the verification outcome and protected by a cryptographic digest, and optionally by a signature. The digest protects the record against modification after the fact; it says nothing about whether the recorded outcome is true. A signed record of a false success is a signed false success.

The implementation is open source and is the author's own. We study it as an instance of a pattern that is common in this class of tools; the relationship is disclosed again in Section 7.

## 3. Related Work

### 3.1 Configuration errors

Configuration errors are a long-standing source of production failures. Yin et al. studied configuration errors in commercial and open-source systems and found them to be widespread, diverse, and poorly served by existing testing practice [3]. Yuan et al. analysed production failures in distributed data-intensive systems and found that a large share could have been prevented by simple tests of configuration and environment [4]. Both results support the premise of this paper: configuration is a program, and its correctness is not established by the absence of syntax errors.

### 3.2 Infrastructure as code and idempotence

Configuration management and infrastructure-as-code tools are built around the idea that a declared state can be applied repeatedly until the system converges on it. Morris describes the practice and its failure modes [5]; Humble and Farley place it in a delivery pipeline [6]; Terraform's plan-and-state model makes the declared-versus-observed distinction explicit [17]; and the site reliability literature treats automation as a mechanism that must be observable and reversible [7]. Idempotence is usually discussed as a property of the apply step. Our concern is the step after it: how the tool decides that convergence occurred. A convergence check that reads the declaration rather than the system has the same defect as textual verification.

### 3.3 Cloud security posture management and auto-remediation

CSPM tools scan cloud accounts for misconfiguration and produce findings; open-source scanners such as Prowler and ScoutSuite are widely used for this purpose [14, 15]. Cloud providers offer remediation actions that invoke automation documents in response to findings [16]. Benchmarks such as the CIS Benchmarks define the target state for common platforms [11], and scanners such as OpenSCAP and Lynis evaluate hosts against similar baselines [12, 13].

The literature on these tools concentrates on detection coverage, false positives, and compliance mapping. The question we study, whether the remediation step can prove that it changed the system, is largely implicit. Where it is addressed, it is addressed by re-running the scanner, which is sound but expensive and is not what the pipelines we examined do.

### 3.4 Audit evidence and compliance

Audit controls require records that are accurate as well as complete. NIST SP 800-53 places audit and accountability controls in the AU family [8], and NIST SP 800-92 describes log management practice [9]. ISO/IEC 27001 requires evidence that controls operate as intended [10]. An evidence record that states a remediation succeeded, but which was produced by a verifier that cannot observe the effective state, does not satisfy the intent of these controls even when it is cryptographically protected. Integrity and accuracy are different properties.

### 3.5 Human-in-the-loop automation

Human oversight is proposed as the remedy for automation risk: the system proposes, a person approves, the system executes [18]. Oversight is only meaningful if the approver sees the state that will result. If the approval screen shows the intended change and the verification screen shows a textual match, the human is confirming an intention rather than a fact. Our results suggest that the interface should display the effective state before and after the change, and that the approval decision should be recorded against that state.

### 3.6 Gap

We are not aware of a measurement of false-success rates in post-remediation verification. Detection has been studied extensively; the semantics of the verification step has not. This paper provides such a measurement for one widely used configuration system and one widely used verification pattern, and shows that the pattern fails precisely where configuration is layered.

## 4. Method

### 4.1 Design

The study is an in vitro experiment with a deterministic corpus. For each configuration we perform the same three steps: apply the remediation algorithm used by the pipeline under study, ask each verification strategy whether the remediation succeeded, and compare that answer with the oracle.

### 4.2 Corpus

The corpus contains 140 cases in four groups. Groups A to C are generated by a deterministic script with no random seed; Group D is a downloaded sample with pinned commits.

**Group A (40 cases).** Realistic configurations without structural traps. The group varies the value of the directive (`yes`, `no`, `prohibit-password`, the deprecated `without-password`), its presence (absent, commented out), its position, and its formatting (tabs, inline comments). It functions as a control: a correct verifier should succeed on all of it, and a remediation algorithm should be able to fix all of it.

**Group B (40 cases).** Structural traps, eight cases each of five kinds: `Include` at the top with a drop-in that enables root login; a trailing `Match` block that enables root login; both together; duplicate directives; and a commented directive shadowed by a drop-in.

**Group C (20 cases).** Edge cases: quoted values, uppercase values, inline comments, CRLF line endings, leading whitespace, multiple spaces, `Match all`, an `Include` of a missing path, an `Include` glob matching two files, an `Include` inside a `Match` block, a `Match` with multiple criteria, a file without a trailing newline, and a drop-in directory containing a non-configuration file.

**Group D (40 cases).** Real-world files. We queried a public code search service for files named `sshd_config`, filtered the results to GitHub repositories, and downloaded each file at a pinned commit, so the sample is reproducible. We kept files with at least three active directives and at most 60 KB, which excludes templates that consist only of commented defaults. The provenance of every file, including repository, path, and commit, is recorded in the artifact manifest.

Each case is a directory containing `sshd_config` and, where relevant, `sshd_config.d/*.conf`. The token `__CASE_DIR__` is replaced with the absolute case path at run time so that `Include` resolves inside a sandbox. Absolute `Include` paths under `/etc/ssh/` are redirected to the sandbox as well, so that the result does not depend on the contents of the host's `/etc`; an included path that does not exist is therefore equivalent to a deployment in which no drop-in has been written, which is the condition the real-world sample represents.

### 4.3 Remediation algorithm

The algorithm is reproduced from the pipeline under study. It reads the file line by line, replaces every non-commented occurrence of the directive with the desired value, and, if no occurrence was found, appends the directive to the end of the file.

```
for each line:
    if line is not a comment and matches ^\s*Directive\s+.*$:
        replace with "Directive value"
if nothing was replaced:
    append "Directive value" at end of file
```

The algorithm performs no validation and has no model of precedence. It is a reasonable implementation of the intent "make the file say the right thing". The experiment asks whether that intent is sufficient.

### 4.4 Verification strategies

V1 and V2 read the file and compare the first or last non-comment occurrence, respectively. They are case-insensitive and ignore leading whitespace. V3 runs `sshd -t` and treats exit status zero as success. V4 runs `sshd -T`, parses the reported value of `permitrootlogin`, and treats `no` as success. A host key is supplied explicitly so that the daemon can start in a sandbox.

### 4.5 Oracle

The oracle is the value of `permitrootlogin` reported by `sshd -T` [2] for the global context, after the remediation has been applied. `sshd -T` performs the same evaluation as the daemon: it processes `Include` in order, applies the first-obtained-value rule, and computes defaults for keywords that are not set. A remediation is counted as effective if and only if this value is `no`.

We use the global context deliberately. A `Match`-scoped change is a legitimate outcome in some settings, but it does not satisfy a finding that asks for a global control. The distinction is itself a reason why textual verification is inadequate: the text cannot express which scope the finding refers to.

### 4.6 Metrics

Let a case be positive if the oracle reports `no` after remediation, and negative otherwise. Let a verifier report success or failure.

- **False-success rate (FSR)** is the proportion of negative cases in which the verifier reports success. This is the error that closes a finding without fixing it.
- **False-failure rate (FFR)** is the proportion of positive cases in which the verifier reports failure.
- **Accuracy** is the proportion of all cases classified correctly.
- **Latency** is the mean wall-clock time of the verification call, measured over three repetitions per case, including process startup for V3 and V4.

Confidence intervals for proportions are Wilson score intervals at 95%.

### 4.7 Guarded remediation

Guarded remediation applies the same edit, then checks the effective state. If the check fails, it prepends a global directive ahead of every `Include` and `Match`, which wins the first-obtained-value rule, and checks again. If the second check also fails, it restores the original file and raises an error. The strategy therefore has three outcomes: applied and verified, applied by fallback and verified, or refused.

Refusal is a feature. A pipeline that cannot establish the effective state should not close the finding.

### 4.8 Field case

To test whether the trap is an artifact of corpus design, we reproduce it on the `sshd_config` installed by Ubuntu 22.04. We copy the stock file to a sandbox, redirect its `Include` to a sandbox directory, add a single vendor drop-in that sets `PermitRootLogin yes`, apply the remediation algorithm, and compare the textual verdict with the oracle.

### 4.9 Second configuration language

To test whether the defect is specific to `sshd_config`, we repeat the experiment on OpenSSH *client* configuration, which is a separate configuration language with its own precedence rules and its own effective-state interface, `ssh -G`. The directive is `StrictHostKeyChecking`, whose default is `ask`; a remediation sets it to `yes`, and success means that `ssh -G example.com` reports `true`.

The corpus has 40 cases in four groups: a control group of 12 without layered constructs; 12 cases in which an `Include` at the top pulls in a drop-in that sets a conflicting value; 8 in which a `Host` block at the end receives the appended directive, so it applies only to that host; and 8 in which a `Match` block does the same. The remediation algorithm and the textual verifier are the ones used in the main experiment, unchanged apart from the directive name. `ssh` refuses configuration files that are writable by other users, so the harness sets restrictive permissions on its sandbox copies; this is an operational detail that a real pipeline would also have to handle.

### 4.10 Reproducibility

The corpus generator, harness, verifiers, guarded implementation, and analysis scripts are released together. The pipeline is:

```
python3 corpus/fetch_real.py --limit 40   # refresh Group D only
python3 corpus/generate.py
python3 src/run_experiment.py --repeats 3
python3 src/run_guarded.py
python3 src/analyze.py
python3 src/make_figure.py
```

The Group D files are shipped with the artifact, so the fetch step is only needed to refresh or extend the sample. All cases, verdicts, and timings are written to CSV, and the tables in Section 5 are generated from that CSV.

## 5. Results

### 5.1 The verification gap

Of the 140 cases, the oracle rejected 3, leaving 137 usable cases. The remediation algorithm failed to change the effective configuration in 37 of them. The distribution is uneven across groups: 0 of 40 in the control group, 32 of 40 in the structural-trap group, 5 of 20 among the edge cases, and 0 of 37 in the real-world sample (Table 1).

**Table 1.** Corpus composition and outcome by group.

| Group | Cases | Rejected by oracle | Usable | Effective change failed | Share of usable |
|---|---|---|---|---|---|
| A, no structural trap | 40 | 0 | 40 | 0 | 0% |
| B, structural traps | 40 | 0 | 40 | 32 | 80% |
| C, edge cases | 20 | 0 | 20 | 5 | 25% |
| D, real-world files | 40 | 3 | 37 | 0 | 0% |
| Total | 140 | 3 | 137 | 37 | 27% |

The three rejected files are not malformed. Two use a key-exchange algorithm introduced in a later OpenSSH release than the one installed on the test host, and one uses a `ListenAddress` form that the host's parser does not accept. The oracle is therefore version-dependent. This is not a flaw of the experiment but a property of effective-state verification in general: the check is only as good as the parser that performs it, and a pipeline that cannot parse the target configuration should treat verification as unavailable rather than as passed. We return to this point in Section 6.

In all 37 failures, V1 reported success. The false-success rate is therefore 37/37, or 100% (95% CI 90.6–100%). V2 and V3 produce the same result on those cases, because the remediation always leaves a line with the desired value somewhere in the file and never introduces a syntax error (Table 2).

**Table 2.** Verification strategies on 137 usable cases. FSR is computed over the 37 cases in which the effective state did not change; FFR over the 100 in which it did.

| Strategy | False successes | FSR (95% CI) | False failures | FFR | Accuracy | Mean latency |
|---|---|---|---|---|---|---|
| V1 first-match text | 37/37 | 100.0% (90.6–100) | 0/100 | 0.0% | 73.0% | 0.10 ms |
| V2 last-match text | 37/37 | 100.0% (90.6–100) | 0/100 | 0.0% | 73.0% | 0.09 ms |
| V3 syntax only (`sshd -t`) | 37/37 | 100.0% (90.6–100) | 0/100 | 0.0% | 73.0% | 12.9 ms |
| V4 effective state (`sshd -T`) | 0/37 | 0.0% (0–9.4) | 0/100 | 0.0% | 100.0% | 13.6 ms |

Syntax validation deserves a qualification. V3 reports success on all 37 semantic failures, but it does reject the three files that the oracle could not parse: on those, its exit status is non-zero and the pipeline would stop. Syntax validation therefore catches invalid input, which is a different error class from a valid but ineffective change. It cannot distinguish the two, because both produce a zero exit status when the edited file is syntactically fine.

Accuracy is the most misleading column. At 73%, V1 appears to be right more often than not. That figure is exactly the proportion of cases in which the remediation happened to work. A verifier that always answers "success" would achieve the same accuracy. The metric cannot distinguish a verifier from a constant, which is why we report FSR separately.

![Figure 1. False successes reported by each verification strategy, over the 37 cases in which the effective configuration did not change.](fig_false_success.png)

### 5.2 Which features cause the failure

Table 3 groups the corpus by the configuration feature responsible. The failures concentrate in two classes: `Include` precedence (26 of 28 cases) and `Match` shadowing (11 of 13).

**Table 3.** Effective-change failures by configuration feature.

| Failure class | Cases | Effective change failed | Naive verification said OK |
|---|---|---|---|
| `Include` precedence | 28 | 26 | 26 |
| `Match` shadowing | 13 | 11 | 11 |
| Duplicate directives | 13 | 0 | 0 |
| Formatting variations | 17 | 0 | 0 |
| Control, no trap | 29 | 0 | 0 |
| Real-world sample | 37 | 0 | 0 |

The two `Include` cases that did not fail are instructive. In one, the main file already set the directive before the `Include`, so the append was redundant but semantically harmless. In the other, the included path did not exist, so the append became the effective value. Neither is a success of the verifier; they are cases in which the trap did not fire.

The two `Match` cases that did not fail are both cases in which the block did not create a shadow. In one, the global directive was already set before the block, so the append was redundant. In the other, the block is `Match all`, which applies to every connection, so the appended directive is effective.

![Figure 2. Cases in which the effective configuration remained unchanged, by configuration feature.](fig_verification_gap.png)

### 5.3 The real-world sample

The 40 files in Group D were downloaded from public repositories at pinned commits. Of these, 37 were usable; the remaining three were rejected by the oracle for the version reasons described above. Four of the 37 contain a layered construct: three use `Include` and one uses `Match`.

None of the 37 produced a false success, because in none of them did the layered construct carry a value that conflicted with the intended change. In the three `Include` cases, the included directory was empty, so the appended directive became the effective value. In the `Match` case, a global directive already set the value before the block.

This is a boundary condition rather than a refutation. The construct is necessary but not sufficient for the defect: the defect fires when an included or matched file supplies a conflicting value. That value comes from the deployment, not from the file that a repository stores. A `sshd_config` file on its own is not a deployment; the drop-ins written by a package, a cloud image, or another configuration tool are part of the state that the file describes, and they are exactly the part that the textual verifier does not read.

The sample also has a methodological limitation: it is a convenience sample of files that happen to be indexed and public, not a random sample of deployments. It can show that the construct exists in real files; it cannot estimate how often the conflicting value exists in real systems. The field case in Section 5.6 supplies one instance of that condition in a mainstream distribution.

### 5.4 Two negative results

Two classes that we expected to be fragile turned out not to be.

**Duplicate directives.** The algorithm replaces every occurrence, not only the first, so a file that sets the directive twice ends up with the desired value in both places. The first-obtained-value rule then yields the desired value. Our hypothesis that duplicates would break the checker was wrong.

**Formatting variations.** CRLF line endings, tabs, multiple spaces, leading whitespace, quoted values, uppercase values, and inline comments did not produce a single failure. The regular expression that the algorithm uses is more robust than its simplicity suggests.

These results matter for the argument. If every class had failed, the study would show only that the implementation is careless. Because formatting and duplication are handled correctly, the failure can be attributed specifically to the absence of a model of configuration semantics. The defect is architectural, not typographical.

### 5.5 Guarded remediation

Guarded remediation was applied to all 140 cases. It produced no silent successes: in every case it accepted, the effective state was `no` after the call. It refused exactly the three cases that the oracle could not parse, and rolled them back (Table 4).

**Table 4.** Guarded remediation on the same 140 cases.

| Outcome | Cases |
|---|---|
| Applied and verified by in-place edit | 100 |
| Applied and verified by prepend fallback | 37 |
| Refused and rolled back | 3 |
| Silent success | 0 |

The fallback is deliberately blunt. Prepending a global directive before every `Include` and `Match` is not the most elegant way to resolve precedence; a production implementation would write to a drop-in with a defined sort order and validate the result. The point of the experiment is that the strategy is defined in terms of the effective state and fails closed, and that this is sufficient to remove the gap.

### 5.6 Field case

On the stock `sshd_config` of Ubuntu 22.04, whose first active directive is `Include /etc/ssh/sshd_config.d/*.conf`, a single vendor drop-in setting `PermitRootLogin yes` is not overridden by an append to the end of the main file. The textual check reports success, and the effective value remains `yes`.

```
effective before remediation : yes
verification (textual)       : True
effective after remediation  : yes
silent success               : True
```

This is the same failure as in Group B, reproduced on a configuration that ships with a mainstream distribution.

### 5.7 Cost

The mean verification latency is 0.10 ms for V1, 0.09 ms for V2, 12.9 ms for V3, and 13.6 ms for V4. The effective-state check therefore costs about 13.5 ms more than the textual check in our environment, and less than 1 ms more than syntax validation, which already pays the cost of starting the daemon binary. Relative to the minutes or hours required for human approval, the difference is not material.

### 5.8 A second configuration language

The client-side experiment reproduces the pattern (Table 5). Of the 40 cases, 28 left the effective setting unchanged, and the textual check reported success in all 28: a false-success rate of 100% (95% CI 88.0–100%). The control group of 12 produced no failures, and `ssh -G` reported the correct state in every case.

**Table 5.** Second target: OpenSSH client configuration, `StrictHostKeyChecking` set to `yes`.

| Group | Cases | Effective change failed | Textual false-success |
|---|---|---|---|
| A, control | 12 | 0 | 0/0 |
| B, `Include` precedence | 12 | 12 | 12/12 |
| C, `Host` block at end | 8 | 8 | 8/8 |
| D, `Match` block at end | 8 | 8 | 8/8 |
| Total | 40 | 28 | 28/28 |

The failure classes are the same in kind and different in syntax: an include that wins the first-obtained-value rule, a `Host` block that scopes the appended directive to one host, and a `Match` block that does the same. The oracle is cheaper here, because `ssh -G` needs no privileged port and no host key. This matters for the argument: effective-state verification is not an `sshd`-specific trick but a design choice available wherever the tool can report how it resolved its own configuration.

The result should not be read as evidence of generality across tools. Both experiments use the same codebase, which means they share a configuration philosophy and a family of parsing conventions. A different daemon or a cloud control plane could behave differently. What the replication does establish is that the defect is not a property of one file format or one directive; it follows the presence of layered precedence, which the two languages implement differently.

The client experiment is reproduced by `second-target/generate.py` and `second-target/run.py` in the artifact.

## 6. Discussion

### 6.1 Why the textual pattern persists

The textual check has properties that are attractive to implementers. It is fast, it needs no privileges, it is deterministic, and it is easy to unit-test: give it a file containing the desired line and assert true. Those tests pass in exactly the cases where the check is not needed. The check fails only in configurations that contain layered precedence, and those configurations are the ones in which the finding is most likely to be real.

There is also an institutional reason. The check is usually written by the same person who wrote the edit, at the same time, against the same mental model of the file. The test and the implementation share the assumption that the file is flat.

### 6.2 Soundness is not prevalence

The two samples answer different questions, and it is worth keeping them apart. The test suite shows that the verifier is unsound: there exist configurations in which it reports success while nothing changed. The real-world sample shows that the construct which enables that unsoundness is present in a minority of committed files, and that the construct alone is not enough, because the included file must also carry a conflicting value.

A pipeline author who tests the verifier on the configuration file in front of them will therefore usually see it pass, and will be right to conclude that it passed on that file. The error is inferring from that observation that the verifier is sound. The right question is not how often the defect fires, but whether it can fire without being noticed. Ours can, and the conditions under which it does are ordinary: a package that ships a drop-in, a cloud image that pre-configures a directive, or a second tool that writes the same directory.

This also explains why the defect survives code review. The checker is short, readable, and correct for the model of the file that its author holds. The flaw is in the model, not in the code, and the model is invisible until a layered configuration is tested.

### 6.3 Evidence inherits the verifier

Pipelines of this kind increasingly attach cryptographic evidence to their decisions: a digest of the execution record, optionally a signature, a timestamp, and an actor identity. These mechanisms answer the question "who claimed this, and has the claim been altered since?" They do not answer the question "is the claim true?".

The distinction is not academic. An auditor who receives a signed record saying that a control was remediated has no way to distinguish a true record from a confidently signed false one. Protecting the integrity of a false statement can make the false statement harder to correct, because it now carries the appearance of verification.

### 6.4 Human approval needs effective state

Human-in-the-loop designs place the operator between the decision and the action. Our results suggest that the operator should also be placed between the action and the closure. Concretely, the approval interface should show the effective value before the change, the effective value after the change, and the provenance of any included file that overrides the intended value. A review screen that shows the diff of an edit is showing an intention; a review screen that shows the effective state is showing a fact.

### 6.5 Beyond sshd

The mechanism generalises to any system whose configuration is layered. `nginx` includes, `sudoers.d`, `systemd` drop-ins, Windows Group Policy, and the merge semantics of cloud identity policies all have the property that a syntactically valid, locally correct edit can be globally ineffective. We tested one such system, OpenSSH client configuration, in Section 5.8, and the defect reproduced without modification. In cloud APIs the analogue of `sshd -T` is a read-back of the resource after the change, which is both the natural verification method and, in most APIs, available at negligible cost.

### 6.6 What counts as verification

We propose a working definition for pipelines of this kind. A remediation is verified when the pipeline observes, through the same interface that the enforcing component uses, that the effective state satisfies the control. A check that reads the intended change, the edited file, or the exit status of an apply command does not meet this definition, however fast and however well tested it is.

The definition carries an obligation that is easy to miss: the interface must belong to the same version of the component as the target. In our real-world sample, three files used syntax that the oracle on the test host did not accept. A pipeline in that position does not have a verification result; it has an inability to verify, and the correct response is to say so rather than to fall back on the text.

## 7. Threats to Validity

**Construct validity.** The oracle is `sshd -T`, and V4 uses the same command. V4's zero false-success rate is therefore true by construction and should not be read as an empirical result about V4's superiority. What the experiment establishes is that the oracle is available, cheap, and decisive, while the textual strategies are not. The oracle is also version-dependent: three real-world files used syntax that the test host's sshd did not accept. An independent oracle, such as a live authentication attempt, would strengthen the construct; we did not run one.

**Internal validity.** The corpus was designed by the author, who knew the failure mode, and the implementation under study is the author's own; the experiment was designed after the defect was discovered in that implementation. Three measures limit the resulting bias. First, the control group is large enough (29 cases without structural traps) to show that the algorithm works when precedence is not involved. Second, the two negative results show that the corpus is not uniformly adversarial: duplicate directives and formatting variations were expected to fail and did not. Third, the generator is deterministic and published, so the corpus can be regenerated and extended by others.

**External validity.** The study covers one directive per target, two configuration languages within one codebase, and one operating-system family. The client-side replication in Section 5.8 shows that the defect is not tied to `sshd_config` or to a single directive, but both experiments share a parser family, so generality across independent tools remains untested. The real-world sample shows that layered constructs appear in four of 37 usable public files, but a file is not a deployment: none of those files carried a conflicting value, so the defect did not fire. The sample is a convenience sample of indexed public repositories, not a random sample of production systems, and it cannot estimate how often the conflicting value is present in practice. The Ubuntu field case supplies one instance of that condition in a mainstream default. The 27% failure rate over all usable cases is a property of the corpus, not a prevalence estimate.

**Conclusion validity.** Latency was measured on a single machine and includes process startup. The absolute values will differ on other hardware; the ratio between V3 and V4, which share the startup cost, is the more portable quantity.

## 8. Limitations and Future Work

Four limitations point to future work.

First, the prevalence question is only partly answered. The real-world sample shows that layered constructs appear in a minority of committed files, and that the construct alone does not fire the defect. What is missing is a study of deployed systems rather than repositories: whether the drop-ins that supply a conflicting value are common in practice is an empirical question about operations, not about code hosting, and it requires access to real hosts or to the configuration management records of an organisation.

Second, generality is tested only within OpenSSH. Repeating the experiment on a different daemon (`nginx`, `httpd`) or on a cloud control plane, where the effective state is read back through an API, would show whether the failure is a property of layered configuration in general. Our expectation, stated as a hypothesis rather than a result, is that it is; the client-side replication in Section 5.8 is consistent with that expectation but does not establish it.

Third, the oracle is static. A live authentication attempt after remediation would test the behavioural claim directly, at the cost of a heavier harness.

Fourth, the human interface is unstudied. Whether showing the effective state to an approver changes the rate at which false successes are caught is an empirical question about interfaces, and it is the natural next step for the human-in-the-loop argument.

## 9. Conclusion

Pipelines that remediate security findings must decide whether the remediation worked. The common answer, reading the configuration text for the desired value, answers a different question. In our experiment, every case in which the effective configuration did not change was reported as a success, and neither last-match scanning nor syntax validation improved the result. The failure is specific to layered configuration semantics: where `Include` and `Match` determine which value wins, text cannot tell you what the system will do.

An effective-state check removes the gap at a cost of milliseconds, and a guarded implementation can apply it without refusing legitimate changes. We suggest that the phrase "remediation verified" should mean that the pipeline has observed the effective state, and that evidence records should state which interface was used to observe it. Without that, verification is an assumption with a timestamp.

## Data and Code Availability

The corpus generator, harness, verifiers, guarded implementation, analysis scripts, raw results, and the second-target experiment are publicly available at https://github.com/drspf1400-droid/verification-gap. The released artifact will be archived with a persistent DOI upon acceptance. The real-world sample is included as a manifest with repository, path, and commit for each file, together with a fetch script, so that the sample can be regenerated or extended. The artifact reproduces every table and figure in this paper from the released CSV files.

## Ethics Statement

The study uses no human subjects and no production systems. The field case operates on a copy of a configuration file in a sandbox and does not modify the host.

## CRediT Authorship Contribution Statement

**Sanaz Pashmforoush:** Conceptualization, Methodology, Software, Validation, Formal analysis, Investigation, Resources, Data curation, Writing – original draft, Writing – review & editing, Visualization, Project administration, Supervision.

## Funding

This research did not receive any specific grant from funding agencies in the public, commercial, or not-for-profit sectors.

## Declaration of Competing Interest

The author declares no known competing financial interests or personal relationships that could have appeared to influence the work reported in this paper.

## Declaration of Generative AI and AI-Assisted Technologies in the Writing Process

The author used a generative AI assistant to draft and edit prose in Sections 1, 4, 5, and 6, and to generate the DOCX layout from Markdown. All technical claims, results, and references were checked by the author, who takes full responsibility for the content.

## References

1. OpenSSH Project. `sshd_config(5)` manual page. https://man.openbsd.org/sshd_config
2. OpenSSH Project. `sshd(8)` manual page. https://man.openbsd.org/sshd
3. Yin, Z., Ma, X., Zheng, J., Zhou, Y., Bairavasundaram, L. N., & Pasupathy, S. (2011). An empirical study on configuration errors in commercial and open source systems. In Proceedings of the 23rd ACM Symposium on Operating Systems Principles (SOSP '11), 159–172. https://doi.org/10.1145/2043556.2043572
4. Yuan, D., Luo, Y., Zhuang, X., Rodrigues, G. R., Zhao, X., Zhang, Y., Jain, P., & Stumm, M. (2014). Simple testing can prevent most critical failures: An analysis of production failures in distributed data-intensive systems. In Proceedings of the 11th USENIX Symposium on Operating Systems Design and Implementation (OSDI '14), 249–265.
5. Morris, K. (2020). Infrastructure as Code: Dynamic Systems for the Cloud Age (2nd ed.). O'Reilly Media.
6. Humble, J., & Farley, D. (2010). Continuous Delivery: Reliable Software Releases through Build, Test, and Deployment Automation. Addison-Wesley.
7. Beyer, B., Jones, C., Petoff, J., & Murphy, N. R. (2016). Site Reliability Engineering: How Google Runs Production Systems. O'Reilly Media.
8. NIST. (2020). Security and Privacy Controls for Information Systems and Organizations. NIST Special Publication 800-53, Revision 5.
9. NIST. (2006). Guide to Computer Security Log Management. NIST Special Publication 800-92.
10. ISO/IEC. (2022). ISO/IEC 27001:2022, Information security, cybersecurity and privacy protection — Information security management systems — Requirements.
11. Center for Internet Security. CIS Benchmarks. https://www.cisecurity.org/cis-benchmarks
12. OpenSCAP. Open Security Content Automation Protocol. https://www.open-scap.org
13. CISOfy. Lynis: Security auditing tool for Linux, macOS, and Unix-based systems. https://cisofy.com/lynis/
14. Prowler. Open-source cloud security platform. https://github.com/prowler-cloud/prowler
15. NCC Group. ScoutSuite: Multi-cloud security auditing tool. https://github.com/nccgroup/ScoutSuite
16. Amazon Web Services. AWS Config remediation actions. https://docs.aws.amazon.com/config/latest/developerguide/remediation.html
17. HashiCorp. Terraform documentation: plan and state. https://developer.hashicorp.com/terraform
18. Monarch, R. (2021). Human-in-the-Loop Machine Learning: Active Learning and Annotation for Human-Centered AI. Manning.
