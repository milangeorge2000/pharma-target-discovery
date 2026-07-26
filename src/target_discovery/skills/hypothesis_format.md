# Hypothesis Output Format

## JSON Schema

```json
{
  "hypothesis": {
    "target_gene": "GENE_SYMBOL",
    "target_protein": "Full Protein Name",
    "uniprot_id": "O14746",
    "confidence": 0.0,
    "scores": {
      "novelty": 0.0,
      "evidence_strength": 0.0,
      "druggability": 0.0
    },
    "evidence_package": [
      {
        "type": "literature|target_disease|trial_landscape|drug_repurposing",
        "source": "PubMed|Open Targets|ClinicalTrials.gov|DrugCentral|OpenFDA",
        "pmid": "optional_PMID_string",
        "score": 0.0,
        "summary": "Brief summary of what this evidence says",
        "url": "https://..."
      }
    ],
    "repurposing_candidates": [
      {
        "drug_name": "Drug Name",
        "mechanism": "Mechanism of action",
        "current_approval": "Currently approved indication",
        "phase": "Approved|Phase 3|Phase 2|Phase 1|Preclinical"
      }
    ],
    "mechanism_hypothesis": "Biological rationale explaining how targeting this gene would affect the disease",
    "novelty_rationale": "Why this target is novel — what gap it fills",
    "status": "hypothesis"
  }
}
```

## Required Fields
- target_gene: HUGO gene symbol (e.g., "TERT")
- target_protein: Full protein name (e.g., "Telomerase Reverse Transcriptase")
- evidence_package: At least 2 pieces of evidence from different sources
- scores: All three scores must be present (0-1 range)
- confidence: Weighted average of all scores

## Optional Fields
- repurposing_candidates: Include if an existing drug targets this gene
- uniprot_id: Include if available from Open Targets
