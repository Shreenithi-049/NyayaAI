# A1.1 — Base Paper Finalisation

**Project:** NyayaAI – AI-Powered Legal Research Engine for Indian Courts

**Date:** 29 December 2026

**Status:** Selected and publication verified

## Selected Base Paper

A Heterogeneous Graph Based on Legal Documents and Legal Statute Hierarchy for Chinese Legal Case Retrieval

**Authors:** Mengzhe Hei, Qingbao Liu, Sheng Zhang, Honglin Shi, Jiashun Duan and Xin Zhang.

**Publication:** IEEE Access, Volume 12, pp. 93502–93516, 2024.

**DOI:** 10.1109/ACCESS.2024.3419139

## Reason for Selection

The paper provides a graph-based legal retrieval methodology that combines textual representations with structured statutory relationships. Its methodology establishes a suitable foundation for extending the existing NyayaAI semantic retrieval system into an Indian commercial legal research platform.

## Core Methodology

- BERT-based legal text representation
- Legal article identification through multitask learning
- Heterogeneous legal graph construction
- Metapath-based representation learning
- Relational rotation and attention mechanisms
- Link prediction and similar-case retrieval

## Published Experimental Results

| Metric | Result |
|---|---:|
| ELAM classification accuracy | 86.7% |
| ELAM F1 score | 89.7% |
| LeCaRD classification accuracy | 99.7% |
| LeCaRD F1 score | 98.6% |
| LeCaRD Precision@5 | 79.4% |
| LeCaRD Precision@10 | 65.3% |
| LeCaRD MAP | 98.8% |
| LeCaRD NDCG@10 | 99.0% |

## Research Gap

The selected paper primarily addresses Chinese similar-case retrieval. Opportunities exist to adapt its methodology to Indian commercial law through multilingual retrieval, precedent authority assessment, temporal applicability, statutory relevance and evidence-grounded legal research.

## Proposed NyayaAI Extension

1. Indian heterogeneous legal knowledge graph.
2. Multilingual hybrid retrieval using BGE-M3 and lexical retrieval.
3. Authority-aware and temporally sensitive legal ranking.
4. Citation and supporting-passage verification.
5. Role-specific professional legal intelligence.

## Evaluation Strategy

The existing Phase I implementation will be evaluated before dataset expansion or algorithmic modification. Phase II improvements will subsequently be measured through controlled retrieval experiments, multilingual benchmarks, ablation studies and evidence-quality evaluation.

Published results from Chinese datasets will not be directly compared with results from Indian datasets as proof of superiority.

## Implementation Decision

Weighted graph traversal and hybrid ranking will be considered as the initial implementation approach. Advanced graph representation learning will be evaluated for feasibility before adoption.

## Limitations

The proposed extensions are research hypotheses and planned implementations. Their novelty, feasibility and effectiveness require further literature comparison and experimental validation.

The selected base paper is verified through the available authors' manuscript. The final publisher PDF should also be retained for academic documentation.