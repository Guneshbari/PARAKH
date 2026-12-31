# Priority 3 CI Remediation — Historical PostgreSQL Migration Verification (`VERIFY-S02-04`)

**Task:** `PRIORITY_03_CI_REMEDIATION`  
**Repository:** `Guneshbari/PARAKH` (`origin`, branch `inti-dev`)  
**Starting Commit:** `3ee15b771481aee61fe140b8e7ce8ae4ea93b612`  
**Failing CI Run:** `CREDORA Full-Stack CI` run `52924364015`, job `postgresql-16-integration` (`163851799655`)

---

## 1. Root Cause

In `backend/tests/test_segment13_postgresql_verification.py`, `test_verify_s02_04_historical_migration_upgrade_from_predecessor` (parametrized over historical predecessor heads `e7f5b0c34d16` and `f1a2b3c4d5e6`) upgrades a disposable PostgreSQL 16 database to `head` via `alembic upgrade head`, and then asserted at line 148:
```python
assert "b2c3d4e5f6a7" in res_cur.stdout
```
Because Priority 2 (`c3d4e5f6a7b8`) and Priority 3 (`d4e5f6a7b8c9`) extended the linear Alembic migration chain from `b2c3d4e5f6a7` -> `c3d4e5f6a7b8` -> `d4e5f6a7b8c9`, `alembic upgrade head` legitimately upgraded each predecessor database to `d4e5f6a7b8c9`. The failure was solely a stale hardcoded head assertion (`b2c3d4e5f6a7`) plus an incomplete post-upgrade table check that did not yet assert `income_sources`, `income_events`, and `income_simulation_runs`.

---

## 2. Remediation Plan

1. Dynamically resolve the single authoritative Alembic head from `backend/alembic.ini` via `ScriptDirectory.get_heads()` (asserting `len(heads) == 1` and `expected_head == "d4e5f6a7b8c9"`).
2. Preserve all `VERIFY-S02-04` predecessor seeding, data survival, `check_consent_has_owner`, and table checks, and expand post-upgrade table verification to include `income_sources`, `income_events`, and `income_simulation_runs`.
3. Add offline regression test `test_alembic_single_head_and_lineage_chain_through_priority3` verifying the unbroken revision chain (`e7f5b0c34d16`, `f1a2b3c4d5e6` -> `a1b2c3d4e5f6` -> `b2c3d4e5f6a7` -> `c3d4e5f6a7b8` -> `d4e5f6a7b8c9`).
4. Re-run both `Backend Regression & Integrity CI` and `CREDORA Full-Stack CI` on `origin/inti-dev` and verify 100% green completion.
