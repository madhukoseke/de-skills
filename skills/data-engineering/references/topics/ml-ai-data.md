# ML and AI data systems — features, training data, embeddings, vector and RAG pipelines

Last verified: 2026-10-07 — practice here is engine-neutral; table-format time travel used for reproducibility is verified in [tech/storage-table-formats.md](../tech/storage-table-formats.md) and the warehouse files.

## Contents

1. Mental model
2. Diagnosis by symptom
3. Design defaults
4. Review checklist

## 1. Mental model

- **Point-in-time correctness**: a training example may use only data that was available at its prediction time. Joining features "as of now" leaks the future into training and produces models that look great offline and fail online.
- **Training–serving skew**: the same feature computed by two code paths (batch for training, a service for serving) drifts. One definition, materialized to an offline store and an online store, avoids it.
- **Reproducibility**: a model is a function of code, data, and parameters. Pin the data with snapshots, time travel, or versioned tables so a training run can be recreated.
- **Embeddings are derived data with a model version.** Changing the embedding model invalidates every stored vector; mixing versions in one index silently degrades retrieval.
- **RAG ingestion is a data pipeline**: sources sync incrementally, documents are chunked and embedded, and every chunk must carry provenance (source, version, access rules) so updates, deletions, and permissions propagate.

## 2. Diagnosis by symptom

### Symptom: a model performs much worse online than offline

**Causes.** Feature leakage (as-of joins missing, labels computed with future data); skew between training and serving feature logic; different null or default handling online.

**Fixes.** Rebuild training sets with as-of joins on event time; serve and train from one feature definition; compare online feature values with offline recomputation for a sample of requests.

### Symptom: retrieval quality dropped and costs rose after an embedding change

**Causes.** Mixed embedding versions in one index; re-embedding everything at once; changed chunking without re-evaluation.

**Fixes.** Version the index by embedding model; build the new index beside the old one, evaluate on a fixed query set, then switch reads; budget the re-embedding job like a backfill.

### Symptom: a subject's data can't be deleted from RAG results

**Cause.** Chunks and vectors lack a link back to the source record or subject.

**Fixes.** Store source identifiers and subject keys as metadata on every chunk; delete by metadata filter across all index versions and caches; include vector stores in the deletion map ([topics/security-governance.md](security-governance.md)).

### Symptom: users retrieve content they shouldn't see

**Cause.** Access controls from the source system weren't carried into the index.

**Fix.** Attach access metadata at ingestion and filter at query time by the caller's permissions; test with restricted fixtures.

### Symptom: features are stale or missing at serving time

**Fixes.** Freshness SLIs on feature tables and online stores; fall back to explicit defaults with monitoring rather than silently serving zeros.

## 3. Design defaults

- Feature tables keyed by entity and event time; training sets built with as-of joins; one definition per feature for training and serving.
- Training data pinned to snapshots or table versions; the version recorded with the model.
- Labels and features separated by time; leakage checks in the training pipeline.
- Embedding pipelines incremental, idempotent by chunk identifier, and versioned by model; indexes rebuilt beside production and cut over after evaluation.
- Chunks carry provenance and access metadata; deletion and permission changes propagate.
- Data-quality checks on features (ranges, null rates, distribution drift) like any published table.

## 4. Review checklist

- **P0** — personal data embedded or indexed without a deletion path; access controls dropped between source and retrieval.
- **P1** — training sets joined without point-in-time logic; different feature code for training and serving; embeddings from several models mixed in one index.
- **P2** — training data not reproducible; no evaluation set for retrieval changes; no freshness monitoring on features.
- **P3** — naming and documentation of features and indexes.
