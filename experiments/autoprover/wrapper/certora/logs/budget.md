# Budget log

After Phase 3+5: 7 jobs, 7 min used of 60 jobs / 600 min (autosetup only; Phase 5 reused its sanity run).

Round 1 (before Generate): 53 jobs / 593 min left. Round 1 spends at most half (~26 jobs, ~290 min), minus a tenth kept for the barrier.
Allowances, weighted by property count (9 / 7 / 3):
- share-accounting: 12 jobs, 130 min
- token-ledgers: 9 jobs, 100 min
- invariants: 5 jobs, 50 min

Early judge for token-ledgers started 13:13Z: no resolver patch or shared-file change pending. token-ledgers used 1 job / ~1 min of 9 / 100.

Barrier after round 1: token-ledgers ACCEPTED (1 job), invariants ACCEPTED (2 jobs), share-accounting REJECTED (5 jobs, 29 min; allowance 12/130, no overrun). No resolver patches or shared-file changes pending.
Round 2: only share-accounting open. Allowance 15 jobs / 150 min.

Round 3: only share-accounting open (REJECT in round 2, record corrections plus one optional spec premise). It used 2 jobs (run 7, the final full run). Judge round 3: ACCEPT.

Before Phase 7 (final, from `prover-cli --budget`, group f49c5047-6866-47ad-a4c5-deee5c239976):
- Total: 23 jobs, 90 min used of 60 jobs / 600 min (38% of jobs, 15% of minutes); 37 jobs / 510 min left; 0 running.
- Setup and sanity (autosetup, msg "Wrapper:"): 7 jobs, 7 min. Phase 5 reused the sanity run.
- share-accounting: 13 jobs, 79 min (round 1: 5 jobs / 29 min; round 2: 6 jobs / 46 min; round 3: 2 jobs, about 4 min). ACCEPTED in round 3.
- invariants: 2 jobs, 3 min. ACCEPTED in round 1.
- token-ledgers: 1 job, 1 min. ACCEPTED in round 1.
- Timeout Resolver calls: 0 (none allotted, to stay within the free-tier budget).
- Hosted property generator: not run (no charge).
