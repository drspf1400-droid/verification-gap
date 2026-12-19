# Real-world sample: provenance and licensing

## What is here

`manifest.json` records, for each of the 40 files:

- the GitHub repository (`repo`)
- the path inside the repository (`path`)
- the commit (`commit`)
- the URL at that commit (`url`)
- whether the file uses `Include` or `Match`

`licenses.json` records the licence detected by the GitHub API for every
repository in the sample.

## Licence audit (run 2026-12-02)

| Detected licence | Repositories |
|---|---|
| MIT | 11 |
| Apache-2.0 | 9 |
| GPL-3.0 | 4 |
| AGPL-3.0 | 2 |
| BSD-3-Clause | 1 |
| BSD-2-Clause | 1 |
| NOASSERTION | 2 |
| no licence file | 5 |

Several files come from copyleft (GPL/AGPL) or unlicensed repositories.
Redistributing those files inside an MIT- or Apache-licensed artifact would
require compliance work that is not worth doing for a 40-file sample.

## Decision

**Do not redistribute the copied files.** Publish

- `manifest.json`
- `licenses.json`
- `fetch_real.py`

and let the reader regenerate the sample:

```bash
python3 corpus/fetch_real.py --limit 40
```

This keeps the artifact's own licence clean, keeps the sample reproducible,
and avoids asserting rights over third-party configuration files. The
manuscript's Data Availability section already describes the sample this way.

## If you prefer to ship the files

Keep only repositories whose detected licence is MIT, Apache-2.0, BSD-2-Clause
or BSD-3-Clause, and include the licence text of each. That reduces the sample
from 40 to 23 files and changes every number in the paper, so it is not
recommended at this stage.
