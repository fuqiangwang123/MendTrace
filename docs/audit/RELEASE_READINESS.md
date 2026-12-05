# Integrated baseline gates

This release target is the GitHub main learning/contributor baseline, not PyPI or server deployment. No extra tag or GitHub Release is required by the current process.

Before integration require: targeted and full offline tests; complete mypy/Ruff/compile/dependency gates; immutable-image required-Docker verification including concurrent repairs; finite stability checks; sdist/wheel inventory and independent installation; exact staged/tree/commit/package privacy scans; and final-head CI. Repository review/protection rules must be respected even when local checks pass.

Merge with a permitted normal method and expected head SHA, then verify remote main, the actual merge commit, its tree and post-merge CI. Do not force push, rewrite history, alter visibility/protection or infer main status from a develop push. Actual local results and remaining product limits are [recorded separately](TEST_VERIFICATION.md).
