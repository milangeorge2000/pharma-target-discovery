# Target Discovery Workflow

## Objective
Discover novel, druggable targets for {disease} by integrating evidence from multiple public data sources.

## Required Steps

### Step 1: Literature Mining
- Search PubMed for recent publications linking genes to {disease}
- Focus on papers published in the last 5 years
- Extract gene symbols, protein names, and key findings from abstracts
- Prioritize papers with mechanistic evidence (in vitro, in vivo, human genetics)

### Step 2: Target-Disease Association
- Query Open Targets Platform for quantitative target-disease association scores
- Filter to targets with association score >= 0.2
- Note which data types support each association (GWAS, eQTL, RNA expression, proteomics, animal models)

### Step 3: Trial Landscape Analysis
- Check ClinicalTrials.gov for existing trials targeting each candidate gene
- Flag genes with NO trials as "novel" opportunities
- Flag genes with failed trials as "risk signals"

### Step 4: Drug Repurposing Scan
- For high-confidence targets, search DrugCentral and OpenFDA for approved drugs
- Prioritize drugs already approved for any indication (known safety)
- Document mechanism of action

### Step 5: Hypothesis Synthesis
- Cross-reference findings across all four sources
- A gene appearing in >=2 sources with consistent direction is high confidence
- Generate ranked hypothesis list with confidence scores

## Quality Criteria
- Each hypothesis must have at least one piece of supporting evidence
- Novelty requires confirmation of no existing trials for that gene in this disease
- Druggability requires either an existing drug or target class assessment
