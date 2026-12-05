# Upstream provenance

MendTrace imports a code snapshot derived from [he-yufeng/CoreCoder](https://github.com/he-yufeng/CoreCoder), version 0.23.0, commit `8844c683af626ceef03ad31e6d34a9c234fc540b`.

The original MIT License and Copyright (c) 2026 Yufeng He are retained verbatim in LICENSE. The original repository history and the previous MendTrace initialization commit were fully backed up locally before creating this independent development baseline. The new repository intentionally starts from a snapshot and does not contain that earlier commit chain; no original author's identity or historical date was edited.

The synchronous Agent loop, model adapters, tools, permissions, hooks, MCP, context, sessions, checkpoints and original tests originate upstream. The inherited package metadata author identifies the upstream author. An import commit in the new repository records snapshot import and engineering work; it does not claim authorship of the inherited implementation.

The initial G0 snapshot changed package/CLI/state identity and added configuration compatibility, isolated validation and CI. The Windows CLI-location test uses the interpreter's scripts installation scheme for both system Python and virtual environments. G0 predates the controlled-repair implementation; its historical verification is not a claim about the current baseline.

Subsequent MendTrace increments implement F001-F012: structured tool results, fixed task/workspace contracts, persistent leases and recovery, exact policy/approval, evidence export, shared model/context budgets, Docker workers, independent verification, frozen evaluation, native Skills, Python indexing/RepoMap and confirmed Memory. Their contracts and original implementation/CI receipts are in [the canonical index](docs/development/task_index.md). Ordinary chat's MCP, Hooks and subagents remain inherited capabilities; they are not default controlled-repair assembly.

Current engineering maintenance adds complete-package type checks, finite stability and parallel-repair checks, packaging/privacy boundaries and separate user/contributor routes. Assistant-only development settings and delegation instructions are local-only. Runtime prompts, product Skills, tests and required notices remain part of the public project. No real-provider repair-rate or manual acceptance result is inferred from these changes.

Other projects are design references, not copied runtime implementations in G0; see THIRD_PARTY_NOTICES.md. Historical documentation and the recoverable Git backup remain local and excluded from distribution. See docs/decisions/0007-independent-development-baseline.md.
