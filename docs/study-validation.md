# Study validation — 2026-11-16

- Production React build passed.
- 21 backend tests passed (one upstream TestClient deprecation warning).
- Tested rolling strength, direction inversion, rank ties, data-gap resets, censored leader duration, delayed paper fills, cancellation, exit reversal, holding limits, costs, replay look-ahead isolation, DST and weekend filtering.
- Checked study route against retained data for 15-minute, one-hour and four-hour strength windows; replay cutoffs and input validation passed with no provider requests.
- Browser interaction checks passed: Previous M15, Latest saved, changing strength window and mobile viewport without horizontal page overflow.
- Browser snapshots are in artifacts/study-desktop.png and artifacts/study-mobile.png.
- Initial default study: 52 usable observations, 39 stored weekend closes excluded, five completed paper scenarios. This is a small stale historical sample, not validation of profitability or T-WIN equivalence.
