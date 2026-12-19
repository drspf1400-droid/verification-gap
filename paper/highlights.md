# Highlights

- Textual verification reported success in all 37 cases where nothing changed
- Last-match scanning and syntax checks produce the same false successes
- Failures stem from Include and Match semantics, not formatting or duplicates
- Effective-state checking removes all silent successes at 13.6 ms per check
- One vendor drop-in defeats textual verification on stock Ubuntu 22.04
