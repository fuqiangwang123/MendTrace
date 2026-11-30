# Upstream provenance

MendTrace imports a code snapshot derived from [he-yufeng/CoreCoder](https://github.com/he-yufeng/CoreCoder), version 0.23.0, commit `8844c683af626ceef03ad31e6d34a9c234fc540b`.

The original MIT License and Copyright (c) 2026 Yufeng He are retained verbatim in LICENSE. The original repository history and the previous MendTrace initialization commit were fully backed up locally before creating this independent development baseline. The new repository intentionally starts from a snapshot and does not contain that earlier commit chain; no original author's identity or historical date was edited.

The synchronous Agent loop, model adapters, tools, permissions, hooks, MCP, context, sessions, checkpoints and original tests originate upstream. The inherited package metadata author identifies the upstream author. An import commit in the new repository records snapshot import and engineering work; it does not claim authorship of the inherited implementation.

G0 changes package/CLI/state identity and adds configuration compatibility, engineering documents, isolated validation, Codex development Skills and CI. The Windows CLI-location test uses the interpreter's scripts installation scheme for both system Python and virtual environments. No F001-F012 business features are implemented.

Other projects are design references, not copied runtime implementations in G0; see THIRD_PARTY_NOTICES.md. Historical documentation and the recoverable Git backup remain local and excluded from distribution. See docs/decisions/0007-independent-development-baseline.md.
