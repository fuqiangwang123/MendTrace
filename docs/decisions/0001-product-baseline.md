# ADR 0001-product-baseline: 固定基线、品牌与许可

状态：最初的品牌/基线决定；其中继承Git历史的策略已由 [ADR0007](0007-independent-development-baseline.md) 取代，原文保留为决定演变记录。

## 背景

上游 CoreCoder 0.23.0 可复现，阶段七旧名称 RepoRepair 与同领域公开项目重名。

## 候选

继续原项目名、双包兼容、独立单包品牌。

## 决定

采用 MendTrace / mendtrace / 0.1.0，固定 8844c683af626ceef03ad31e6d34a9c234fc540b，保留历史和 MIT。

## 优缺点与影响

独立定位、避免双内核；代价是 imports/CLI/状态路径需迁移，旧状态不自动读取。

## 证据与复审条件

来自阶段七总方案、功能规格和本轮用户确认。初始化回归失败或上游升级确有必要时单独评审。
