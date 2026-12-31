# Roadmap

**Now: v7 beta.** The portable skill, optional Claude plugin, local diagnosis
tools, fourteen SQL failure cases and the dbt walkthrough are ready to try.
beta.2 fixes the [unsafe `MERGE` example](CHANGELOG.md) and rewrites the
description so clients load the skill more often. Follow the
[checklist](docs/release-checklist.md) before tagging a prerelease.

**Next 30 days.** Collect synthetic incidents, fix setup friction and add
regression tests for the most frequent wrong-data and retry failures.
[Run the practitioner pilot](docs/pilot.md) and review the [first measurements](docs/reports/beta-1.md). Prioritize missed activations and cases where a wrong diagnosis looks plausible.

**Days 31–60.** Review the pilot, independently grade the [controlled study](docs/evaluation.md)
and publish any changes to the preliminary findings. Independently assess
overlapping tasks with [ADE-bench](https://github.com/dbt-labs/ade-bench)
and [DE-Bench](https://github.com/astronomer/de-bench) when infrastructure and budget are available.

**Days 61–90.** Publish stable v7 only after the evidence passes. Otherwise
publish the gaps and continue the preview. Prioritize real Spark jobs and
scheduler fixtures from contributor demand. Keep connectors optional.
