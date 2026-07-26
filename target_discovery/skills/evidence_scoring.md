# Evidence Scoring Guide

## Scoring Rules

### Novelty Score (0-1)
| Condition | Score |
|-----------|-------|
| No trials targeting this gene in {disease} | +0.4 |
| < 5 PubMed papers linking gene to {disease} | +0.3 |
| No published hypothesis for this target in {disease} | +0.2 |
| Target not previously suggested by this system | +0.1 |
| **Total possible** | **1.0** |

### Evidence Strength Score (0-1)
| Evidence Type | Weight | Max |
|--------------|--------|-----|
| Open Targets score > 0.5 | +0.2 | 0.2 |
| Multiple data types (>=2 of: GWAS, eQTL, RNA, proteomics, animal model) | +0.2 | 0.2 |
| Recent publication (last 2 years) | +0.1 | 0.1 |
| In vitro mechanistic evidence | +0.15 | 0.15 |
| In vivo animal model evidence | +0.15 | 0.15 |
| Human genetic validation (Mendelian randomization, rare variants) | +0.2 | 0.2 |
| **Total possible** | | **1.0** |

### Druggability Score (0-1)
| Condition | Score |
|-----------|-------|
| Existing approved drug targeting this protein | +0.4 |
| Target class is druggable (kinase, GPCR, ion channel, enzyme, nuclear receptor) | +0.3 |
| Known 3D structure or binding site | +0.2 |
| Drug-like small molecule can modulate (not protein-protein interaction) | +0.1 |
| **Total possible** | **1.0** |

### Final Score Calculation
```
total = (novelty * novelty_weight) + (evidence * evidence_weight) + (druggability * druggability_weight)
```

Threshold: total >= grader_threshold → PASS, else → FAIL
