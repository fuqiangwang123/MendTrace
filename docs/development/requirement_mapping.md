# Requirements and implementation map

The public contracts are the twelve specifications in [the project plan](../../PLANS.md). The canonical [74-subtask index](task_index.md) preserves acceptance criteria, dependencies, original commits and public CI receipts. It is an engineering traceability record, not a personal development instruction.

| Contract | Implementation | Primary verification |
|---|---|---|
| F001 structured tools | mendtrace/tools, runtime/validation | unit tool result/validation tests |
| F002 fixed input/workspace | tasks/spec, repository | task/workspace tests |
| F003 persistent state | state, tasks/controller | state/lease/recovery tests |
| F004 policy/approval | policy | exact approval/protected path tests |
| F005 evidence | evidence | redaction/artifact/report tests |
| F006 model/context/budget | models, contextual | adapter fault/budget tests |
| F007 isolation | execution | required-Docker suite |
| F008 independent verification | verification | baseline/patch/integrity tests |
| F009 evaluation | evaluation | frozen admission/denominator tests |
| F010 Skills | skills | discovery/hash/injection tests |
| F011 Python index/RepoMap | indexing | invalidation/budget tests |
| F012 confirmed Memory | memory | scope/TTL/lifecycle tests |

Exact test files and the four acceptance groups per feature are documented in each specification. Public specifications describe intended contracts; current implementation and measured evidence are authoritative for capability claims. Personal source instructions and learning/job materials are not part of this mapping.
