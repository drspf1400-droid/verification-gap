# Cover letter

Dear Editor-in-Chief,

I submit the manuscript **"Verified or Assumed? Measuring the Soundness of
Post-Remediation Verification in Policy-Governed Cloud Hardening"** for
consideration as a research article in the *Journal of Information Security
and Applications* (Elsevier).

Automated remediation is now a standard component of cloud security
pipelines, and the phrase "remediation verified" appears in dashboards, audit
trails, and compliance reports. The manuscript asks what that phrase actually
establishes. It shows that the common implementation, a textual search of the
configuration file for the desired directive, can report success while the
effective configuration is unchanged. Using `sshd -T` as ground truth, every
one of the 37 cases in which the remediation did not take effect was reported
as a success. Syntax validation and last-match scanning perform no better. The
manuscript then shows that the failure is caused by configuration semantics
(`Include` precedence and `Match` shadowing) rather than by string parsing,
and that an effective-state check removes the gap at a cost of milliseconds.

I believe the work fits the scope of the *Journal of Information Security and
Applications* for three reasons. First, it addresses the practical
trustworthiness of security automation—an applied information security
problem with direct implications for security operations and auditability.
Second, it reports both a positive and a negative result with a reproducible
artifact, including the cases in which the defect did not fire, rather than
another framework proposal. Third, it connects verification soundness to
evidence integrity: a cryptographically protected record of a false success is
still a false success, and the manuscript argues that evidence records should
state which interface was used to observe the system.

The study combines a 100-case test suite with 40 configuration files sampled
from public repositories at pinned commits, and separates the soundness of the
verification strategy from the prevalence of the deployment condition that
triggers it. The corpus, harness, verifiers, and reference implementation are
publicly available at https://github.com/drspf1400-droid/verification-gap and
archived at https://doi.org/10.5281/zenodo.25415473, and every table and
figure can be regenerated from the released CSV files.
The study involves no human subjects and no production systems.

The manuscript is original, has not been published in a peer-reviewed journal,
and is not under consideration for publication elsewhere. A preprint of the
manuscript and the artifact are publicly archived at
https://doi.org/10.5281/zenodo.25415473. The author approves the manuscript and
declares no competing interests.

Sincerely,

Sanaz Pashmforoush
Department of Computer Engineering, West Tehran Branch, Islamic Azad University, Tehran, Iran
Email: sanazp1400@iau.ac.ir | ORCID: 0009-0004-1209-1277
