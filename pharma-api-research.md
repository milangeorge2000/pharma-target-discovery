# Pharmaceutical Data APIs - Research Summary

## Table of Contents
1. [openFDA Platform Overview](#1-openfda-platform-overview)
2. [FDA Drug Shortages API](#2-fda-drug-shortages-api)
3. [FDA Recall Enforcement API](#3-fda-recall-enforcement-api)
4. [FDA Warning Letters API](#4-fda-warning-letters-api)
5. [FDA Form 483 API](#5-fda-form-483-api)
6. [FDA Import Alerts](#6-fda-import-alerts)
7. [FDA Orange Book API](#7-fda-orange-book-api)
8. [Drugs@FDA API](#8-drugsfda-api)
9. [NDC Directory API](#9-ndc-directory-api)
10. [RxNorm API (NLM)](#10-rxnorm-api-nlm)
11. [DailyMed API (NLM)](#11-dailymed-api-nlm)
12. [RxClass API](#12-rxclass-api)
13. [UNII / GSRS](#13-unii--gsrs)
14. [EMA ePI](#14-ema-epi)
15. [ClinicalTrials.gov API](#15-clinicaltrialsgov-api)
16. [WHO Essential Medicines](#16-who-essential-medicines)
17. [USPTO PatentsView API](#17-uspto-patentsview-api)
18. [DAG-Based Ingestion Pipeline Design](#18-dag-based-ingestion-pipeline-design)
19. [Drug Name Normalization Best Practices](#19-drug-name-normalization-best-practices)

---

## 1. openFDA Platform Overview

### Base URL
```
https://api.fda.gov/
```

### Architecture
- Elasticsearch-based REST API
- Serves public FDA data about drugs, devices, foods, tobacco, and more
- Returns JSON by default

### Authentication
- **No API key required** for basic usage
- Optional API key for higher rate limits (register at open.fda.gov)
- Without key: 120 requests/minute, 5,000 requests/day
- With key: 240 requests/minute, 10,000 requests/day

### Data Format
```json
{
  "meta": {
    "disclaimer": "...",
    "terms": "https://open.fda.gov/terms/",
    "license": "https://open.fda.gov/license/",
    "last_updated": "...",
    "results": { "skip": 0, "limit": 1, "total": 12345 }
  },
  "results": [ ... ]
}
```

### Query Parameters
| Parameter | Description |
|-----------|-------------|
| `search` | Filter by field:value (e.g., `search=generic_name:"aspirin"`) |
| `sort` | Sort by field (`:asc` or `:desc`) |
| `count` | Count unique values of a field |
| `limit` | Max records to return (max 1000) |
| `skip` | Skip N records for pagination (max 25000) |

### Pagination
- `skip`/`limit` for up to 26,000 results
- `search_after` for unlimited scrolling (use `Link` header for next page URL)
- Bulk downloads available at `https://api.fda.gov/download.json`

### Rate Limits
| Tier | Requests/Min | Requests/Day |
|------|-------------|-------------|
| No API key | 120 | 5,000 |
| With API key | 240 | 10,000 |

### Drug Endpoints
| Endpoint | URL |
|----------|-----|
| Adverse Events | `/drug/event.json` |
| Product Labeling | `/drug/label.json` |
| NDC Directory | `/drug/ndc.json` |
| Recall Enforcement | `/drug/enforcement.json` |
| Orange Book | `/drug/orangebook.json` |
| Drugs@FDA | `/drug/drugsfda.json` |
| Drug Shortages | `/drug/drugshortages.json` |

---

## 2. FDA Drug Shortages API

### Endpoint
```
https://api.fda.gov/drug/drugshortages.json
```

### Authentication
None required (optional API key for higher limits)

### Data Format
JSON; updated **daily**; covers 2012-present

### Key Fields for Supply Chain Monitoring
| Field | Type | Description |
|-------|------|-------------|
| `generic_name` | string | Generic drug name |
| `proprietary_name` | string | Brand name |
| `company_name` | string | Manufacturer name |
| `status` | string | Current shortage status |
| `shortage_reason` | string | Reason for shortage |
| `availability` | string | Availability information |
| `dosage_form` | string | Dosage form |
| `strength` | array | Drug strength(s) |
| `package_ndc` | string | NDC code |
| `therapeutic_category` | array | Therapeutic category |
| `update_type` | string | Type of update (new, resolved, etc.) |
| `update_date` | string | Last update date |
| `change_date` | string | Date of change |
| `discontinued_date` | string | Discontinuation date |
| `initial_posting_date` | string | When first posted |
| `resolved_note` | string | Resolution notes |
| `related_info` | string | Related information |
| `related_info_link` | string | Link to related info |
| `presentation` | string | Product presentation |
| `openfda` | object | Harmonized identifiers (RxCUI, NDC, etc.) |

### Example Query
```
https://api.fda.gov/drug/drugshortages.json?search=status:"Current"&limit=100
```

### Supply Chain Relevance: **CRITICAL**
Direct indicator of supply disruptions, manufacturing issues, and discontinuations.

---

## 3. FDA Recall Enforcement API

### Endpoint
```
https://api.fda.gov/drug/enforcement.json
```

### Authentication
None required

### Data Format
JSON; updated **weekly**; covers 2004-present

### Key Fields
| Field | Type | Description |
|-------|------|-------------|
| `recall_number` | string | FDA recall identifier |
| `event_id` | string | Unique event ID |
| `status` | string | Ongoing, Completed, Terminated |
| `classification` | string | Class I/II/III severity |
| `recalling_firm` | string | Company issuing recall |
| `product_description` | string | Product details |
| `product_type` | string | Drug, biologic, etc. |
| `reason_for_recall` | string | Root cause |
| `recall_initiation_date` | string | When recall started |
| `report_date` | string | Report publication date |
| `distribution_pattern` | string | Geographic distribution |
| `product_quantity` | string | Amount in distribution |
| `voluntary_mandated` | string | Voluntary or FDA-mandated |
| `city` / `state` / `country` | string | Location fields |
| `code_info` | string | Lot/batch codes |
| `initial_firm_notification` | string | How firm was notified |
| `termination_date` | string | When recall terminated |
| `center_classification_date` | string | Classification date |
| `openfda` | object | Harmonized identifiers |

### Example Query
```
https://api.fda.gov/drug/enforcement.json?search=classification:"Class+I"&sort=recall_initiation_date:desc&limit=100
```

### Supply Chain Relevance: **HIGH**
Directly indicates product removal from supply chain, quality issues, and manufacturing failures.

---

## 4. FDA Warning Letters API

### Status: NOT available via openFDA
FDA Warning Letters are **not** currently served through the openFDA API. They must be accessed via:
- **FDA Website**: https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters
- **FOIA requests**
- **FDA's enforcement actions page**
- **Scraping** the FDA warning letters database

### Data Available (from FDA website)
- Company name and address
- Date issued
- Issuing office
- Subject/violations
- Close-out date

### Supply Chain Relevance: **HIGH**
Warning letters signal regulatory compliance issues that may lead to supply disruptions, recalls, or import refusals.

---

## 5. FDA Form 483 API

### Status: NOT available via openFDA
Form 483 observations are **not** available through a public API. Access methods:
- **FOIA requests** to FDA
- **FDA's EIR (Establishment Inspection Report) database** (limited public access)
- **Third-party aggregators** (e.g., FDAzilla, RegDesk)

### What is Form 483
Inspectional observations issued when FDA investigators find conditions that may violate the Food, Drug, and Cosmetic Act.

### Supply Chain Relevance: **HIGH**
Form 483s are leading indicators of potential manufacturing quality issues that could lead to supply disruptions.

---

## 6. FDA Import Alerts

### Status: NOT available via openFDA API
FDA Import Alerts are accessible via:
- **FDA Import Alert Database**: https://www.accessdata.fda.gov/cms_ia/importalerts.html
- **Import Refusal Reports**: https://www.fda.gov/imports/imports-refusal-report
- **Import Safety Action Reports**

### Data Available
- Alert number and title
- Detention without physical examination criteria
- Products/firms subject to the alert
- Reason for the alert
- Date of issuance/updates

### Supply Chain Relevance: **HIGH**
Import alerts block products at the border, directly impacting drug supply availability.

---

## 7. FDA Orange Book API

### Endpoint
```
https://api.fda.gov/drug/orangebook.json
```

### Authentication
None required

### Data Format
JSON; updated **monthly**

### Key Fields
| Field | Type | Description |
|-------|------|-------------|
| `product_number` | string | Orange Book product ID |
| `approval_date` | string | FDA approval date |
| `approved_prior_to_1982` | boolean | Pre-1982 approval flag |
| `products` | array | Product details (form, route, TE code) |
| `patents` | array | Patent numbers and expiration dates |
| `exclusivity` | array | Exclusivity periods |

### Sub-fields in `products[]`
- `application_number` (NDA/ANDA number)
- `brand_name`
- `dosage_form`
- `route`
- `active_ingredients`
- `te_code` (therapeutic equivalence code)

### Supply Chain Relevance: **MEDIUM**
Patent/exclusivity data predicts generic entry timing; TE codes identify substitutable products critical for shortage mitigation.

---

## 8. Drugs@FDA API

### Endpoint
```
https://api.fda.gov/drug/drugsfda.json
```

### Authentication
None required

### Data Format
JSON; updated **daily (Mon-Fri)**; covers 1939-present

### Key Fields
| Field | Type | Description |
|-------|------|-------------|
| `application_number` | string | NDA/ANDA/BLA number |
| `sponsor_name` | string | Sponsor/applicant name |
| `openfda` | object | Harmonized identifiers |
| `products` | object | Product details |
| `submissions` | object | Submission history (type, date, status) |

### Supply Chain Relevance: **MEDIUM**
Approval data and submission history help track market entry/exit of drug products; sponsor information identifies manufacturers.

---

## 9. NDC Directory API

### Endpoint
```
https://api.fda.gov/drug/ndc.json
```

### Authentication
None required

### Data Format
JSON; updated **daily**

### Key Fields
| Field | Type | Description |
|-------|------|-------------|
| `product_id` | string | Unique product identifier |
| `product_ndc` | string | National Drug Code |
| `spl_id` | string | Structured Product Labeling ID |
| `product_type` | string | HUMAN PRESCRIPTION/OTC DRUG, etc. |
| `finished` | boolean | Whether product is finished |
| `brand_name` | string | Brand name |
| `brand_name_base` | string | Base brand name |
| `brand_name_suffix` | string | Brand suffix |
| `generic_name` | string | Generic/ingredient name |
| `dosage_form` | string | Dosage form |
| `route` | string | Route of administration |
| `marketing_start_date` | date | Marketing start date |
| `marketing_end_date` | string | Marketing end date (discontinued) |
| `marketing_category` | string | Marketing category |
| `application_number` | string | Associated application |
| `pharm_class` | string | Pharmacologic class |
| `dea_schedule` | string | DEA schedule |
| `listing_expiration_date` | date | Listing expiration |
| `active_ingredients` | object | Ingredient name, strength |
| `packaging` | object | Package NDC, description |
| `openfda` | object | Harmonized identifiers |

### Supply Chain Relevance: **CRITICAL**
Definitive source for marketed drug products, NDC codes, active/inactive status, and packaging details. Essential for tracking which products are available in the supply chain.

---

## 10. RxNorm API (NLM)

### Base URL
```
https://rxnav.nlm.nih.gov/REST/
```

### Authentication
**None required**; no license needed (RxNorm is non-proprietary)

### Data Format
JSON or XML; controlled by `Accept` header or `.json`/`.xml` extension

### Rate Limits
- No published rate limits
- Terms of Service require reasonable use
- Recommended: cache responses, avoid excessive polling

### Key Endpoints
| Function | Endpoint | Description |
|----------|----------|-------------|
| findRxcuiByString | `/rxcui?name={drugname}` | Get RxCUI by drug name |
| findRxcuiById | `/rxcui?idtype={type}&id={id}` | Get RxCUI by identifier (NDC, etc.) |
| getRxNormName | `/rxcui/{rxcui}` | Get concept name |
| getNDCs | `/rxcui/{rxcui}/ndcs` | Get NDCs for an RxCUI |
| getNDCProperties | `/ndcproperties?id={ndc}` | Get NDC details |
| getRelatedNDCs | `/relatedndc?rxcui={rxcui}` | Related NDCs |
| getAllProperties | `/rxcui/{rxcui}/allProperties` | All concept properties |
| getGenericProduct | `/rxcui/{rxcui}/generic` | Unbranded RxCUI |
| getProprietaryInformation | `/rxcui/{rxcui}/proprietary` | Brand names, vendors |
| getDrugs | `/drugs?name={name}` | Drugs related to a name |
| getApproximateMatch | `/approximateTerm?term={term}` | Approximate name matching |
| getRxNormVersion | `/version` | Current version info |
| getAllHistoricalNDCs | `/rxcui/{rxcui}/allhistoricalndcs` | Historical NDCs |
| getNDCStatus | `/ndcstatus?ndc={ndc}` | NDC active/inactive status |

### Key Data Concepts
- **RxCUI**: RxNorm Concept Unique Identifier - the canonical key for drug normalization
- **TTY (Term Type)**: IN (ingredient), PIN (precise ingredient), SBD (branded drug), SCD (clinical drug), GPCK (generic pack), BPCK (branded pack)
- **Scope**: Active, Current, Current+Historical

### Supply Chain Relevance: **CRITICAL**
RxCUI is the **universal drug identifier** for cross-referencing all other APIs. Essential for normalizing drug names across disparate data sources.

---

## 11. DailyMed API (NLM)

### Base URL
```
https://dailymed.nlm.nih.gov/dailymed/services/v2/
```

### Authentication
None required

### Data Format
JSON; SPL (Structured Product Labeling) data

### Key Endpoints
| Endpoint | Description |
|----------|-------------|
| `/druglabels?name={name}` | Search drug labels by name |
| `/druglabels?ndc={ndc}` | Search by NDC |
| `/druglabels?rxcui={rxcui}` | Search by RxCUI |
| `/druglabels/{setid}` | Get specific label by Set ID |
| `/scheduling` | Get recent label updates |

### Key Data Fields
- Full prescribing information (package inserts)
- Active/inactive ingredients
- Indications and usage
- Dosage and administration
- Contraindications, warnings, adverse reactions
- How supplied / storage
- Manufacturer information
- SPL Set ID and version

### Data Volume
- ~158,100 labeling documents currently in database
- Updated regularly as new labels are submitted to FDA

### Supply Chain Relevance: **MEDIUM**
Labeling data provides manufacturer info, ingredient details, and supply/storage requirements. Useful for verifying product identity and availability.

---

## 12. RxClass API

### Base URL
```
https://rxnav.nlm.nih.gov/REST/rxclass/
```

### Authentication
None required; no license needed

### Data Format
JSON or XML

### Key Endpoints
| Function | Endpoint | Description |
|----------|----------|-------------|
| getClassByRxNormDrugId | `/class/byRxcui?rxcui={id}` | Classes containing a drug RxCUI |
| getClassByRxNormDrugName | `/class/byDrugName?name={name}` | Classes containing a named drug |
| getClassMembers | `/classMembers?classId={id}` | All drugs in a class |
| findClassByName | `/class/byName?name={name}` | Find class by name |
| findClassesById | `/class/byId?classId={id}` | Find class by ID |
| getAllClasses | `/allClasses?classType={type}` | All classes of a type |
| getClassTree | `/classTree?classId={id}` | Subclasses/descendants |
| getClassGraphBySource | `/classGraph?classId={id}&relaSource={src}` | Class hierarchy path |
| findSimilarClassesByDrugList | `/class/similarByRxcuis?rxcuis={list}` | Similar classes by drug list |
| getSourcesOfDrugClassRelations | `/relaSources` | Available class sources |
| getClassTypes | `/classTypes` | Available class types |

### Class Types Available
- EPC (Established Pharmacologic Class)
- MoA (Mechanism of Action)
- PE (Physiologic Effect)
- VA (VA Class)
- ATC (Anatomical Therapeutic Chemical)
- NDFRT (NDF-RT)
- DISEASE (MeSH disease classes)
- CHEMICLASS (Chemical classification)

### Supply Chain Relevance: **MEDIUM**
Drug class membership enables therapeutic substitution analysis during shortages; identifies alternative treatments when specific products are unavailable.

---

## 13. UNII / GSRS

### UNII (Unique Ingredient Identifier)

#### openFDA Endpoint
```
https://api.fda.gov/other/unii.json
```

#### FDA GSRS (Global Substance Registration System)
```
https://gsrs.ncats.io/
```

### Authentication
None required

### Data Format
JSON; ~175,107 substance records (as of July 2026)

### Key Fields
| Field | Description |
|-------|-------------|
| `unii` | Unique Ingredient Identifier code |
| `name` | Substance name |
| `substance_type` | Chemical, polymer, structural, etc. |
| `ingredient_type` | Active, inactive, etc. |
| `molecular_formula` | Chemical formula |
| `smiles` | SMILES notation |
| `inchi` | InChI identifier |
| `synonyms` | Alternative names |

### Bulk Download
```
https://download.open.fda.gov/other/unii/other-unii-0001-of-0001.json.zip
```
(3.46 MB, 175,107 records)

### Supply Chain Relevance: **HIGH**
UNII codes provide substance-level identification independent of brand names, enabling tracking of active pharmaceutical ingredients (APIs) across the supply chain.

---

## 14. EMA ePI (European Medicines Agency)

### Website
```
https://www.ema.europa.eu/en/medicines
```

### API Status: **No public REST API**
EMA does not provide a public API for medicine data. Access methods:
- **EMA Medicine search**: Web-based search at ema.europa.eu/en/medicines
- **Download medicine data**: Excel downloads available at `/en/medicines/download-medicine-data`
- **EPAR (European Public Assessment Reports)**: Published for each centrally authorized medicine
- **National registers**: Links to EU member state medicine databases

### Data Available
- Medicine name and active substance
- Authorization status and date
- Therapeutic area
- EPAR documents (assessment reports, labels)
- Medicine shortages information
- Safety communications

### Supply Chain Relevance: **MEDIUM**
EU market data for drugs marketed in Europe; shortages data from EU member states; useful for global supply chain visibility.

---

## 15. ClinicalTrials.gov API

### Base URL
```
https://clinicaltrials.gov/api/v2/
```

### Authentication
None required

### Data Format
JSON

### Key Endpoints
| Endpoint | Description |
|----------|-------------|
| `/studies` | Search/list clinical studies |
| `/studies/{nctId}` | Get specific study by NCT ID |
| `/stats` | API usage statistics |
| `/fields` | Available fields listing |

### Query Parameters
- `query.term` - Search terms (e.g., `AREA[Condition]cancer`)
- `query.cond` - Condition/disease filter
- `query.intr` - Intervention/treatment filter
- `query.locn` - Location filter
- `filter.overallStatus` - Study status filter
- `fields` - Comma-separated list of fields to return
- `pageSize` - Results per page (max 1000)
- `pageToken` - Pagination token

### Key Fields for Drug Development Tracking
- `protocolSection.identificationModule` - NCT ID, title, organization
- `protocolSection.statusModule` - Study status, start/completion dates
- `protocolSection.descriptionModule` - Study description
- `protocolSection.conditionsModule` - Conditions being studied
- `protocolSection.armGroupInterventionModule` - Interventions (drug names)
- `protocolSection.designModule` - Study design details
- `protocolSection.sponsorCollaboratorsModule` - Sponsors
- `protocolSection.eligibilityModule` - Eligibility criteria

### Supply Chain Relevance: **LOW-MEDIUM**
Pipeline intelligence: tracks drugs in clinical development, predicts future market entries, and identifies potential supply needs for investigational products.

---

## 16. WHO Essential Medicines

### Website
```
https://www.who.int/teams/health-product-policy-and-standards/essential-medicines-and-health-products/who-model-list-of-essential-medicines
```

### API Status: **No public API**
WHO does not provide a REST API for the Essential Medicines List (EML). Access methods:
- **WHO EML downloads**: Excel/PDF from the WHO website
- **WHO ATC Classification**: https://www.whocc.no/atc_ddd_index/ (has searchable web interface)
- **WHO Prequalification data**: https://extranet.who.int/prequalification/

### Data Available
- List of essential medicines (updated every 2 years)
- ATC (Anatomical Therapeutic Chemical) codes
- DDD (Defined Daily Dose) values
- Formulations and strengths
- Indications

### Supply Chain Relevance: **MEDIUM**
Identifies globally critical medicines; helps prioritize supply chain monitoring for essential drugs; useful for global health supply chain planning.

---

## 17. USPTO PatentsView API

### Base URL
```
https://api.patentsview.org/
```

### Authentication
- **API key required** (free registration at https://api.patentsview.org/)
- Pass key via `api_key` query parameter or `X-Api-Key` header

### Data Format
JSON

### Key Endpoints
| Endpoint | Description |
|----------|-------------|
| `/patents` | Search patents |
| `/assignees` | Search patent assignees |
| `/inventors` | Search inventors |
| `/organizations` | Search organizations |
| `/locations` | Search locations |

### Query Structure
```json
POST /patents
{
  "q": {"patent_title": "drug formulation"},
  "f": ["patent_number", "patent_title", "patent_date", "assignees"],
  "o": {"page": 1, "per_page": 25}
}
```

### Key Fields
| Field | Description |
|-------|-------------|
| `patent_number` | US patent number |
| `patent_title` | Title of patent |
| `patent_date` | Grant date |
| `patent_type` | Utility, design, plant |
| `assignees` | Patent owners |
| `inventors` | Named inventors |
| `patent_claims` | Patent claims text |
| `cpcs` | Cooperative Patent Classification |
| `uspcs` | US Patent Classification |
| `references` | Cited references |

### Supply Chain Relevance: **MEDIUM**
Patent data helps predict generic entry dates (linked to Orange Book patents), identify API manufacturers, and track technology landscape for supply chain risk assessment.

---

## 18. DAG-Based Ingestion Pipeline Design

### Architecture Overview

```
┌──────────────────────────────────────────────────────────────────┐
│                     ORCHESTRATION LAYER                          │
│                   (Apache Airflow / Prefect)                     │
├──────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌─────────┐           │
│  │  FDA    │  │  NLM    │  │  EMA    │  │  WHO    │           │
│  │  Group  │  │  Group  │  │  Group  │  │  Group  │           │
│  └────┬────┘  └────┬────┘  └────┬────┘  └────┬────┘           │
│       │            │            │            │                  │
│  ┌────▼────┐  ┌────▼────┐  ┌───▼────┐  ┌───▼────┐            │
│  │Extract  │  │Extract  │  │Extract │  │Extract │            │
│  │(Shortage│  │(RxNorm) │  │(EMA    │  │(WHO    │            │
│  │ Recall  │  │(DailyMed│  │ download│  │ download│            │
│  │ NDC, OB │  │(RxClass)│  │ & parse│  │ & parse│            │
│  │ DrugsFDA│  │(UNII)   │  │        │  │        │             │
│  └────┬────┘  └────┬────┘  └───┬────┘  └───┬────┘            │
│       │            │           │            │                   │
│  ┌────▼────────────▼───────────▼────────────▼────┐             │
│  │           NORMALIZATION LAYER                  │             │
│  │  (RxCUI mapping, NDC normalization, UNII join) │             │
│  └────────────────────┬──────────────────────────┘             │
│                       │                                         │
│  ┌────────────────────▼──────────────────────────┐             │
│  │            VALIDATION LAYER                    │             │
│  │  (Schema validation, dedup, quality checks)    │             │
│  └────────────────────┬──────────────────────────┘             │
│                       │                                         │
│  ┌────────────────────▼──────────────────────────┐             │
│  │            LOADING LAYER                       │             │
│  │  (Load to data warehouse / data lake)          │             │
│  └───────────────────────────────────────────────┘             │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
```

### DAG Structure (Airflow Example)

```python
from airflow import DAG
from airflow.operators.python import PythonOperator
from datetime import datetime, timedelta

default_args = {
    'owner': 'supply-chain',
    'depends_on_past': False,
    'retries': 3,
    'retry_delay': timedelta(minutes=5),
}

dag = DAG(
    'pharma_data_ingestion',
    default_args=default_args,
    schedule_interval='@daily',
    start_date=datetime(2024, 1, 1),
    catchup=False,
)

# Group 1: FDA APIs (high frequency, daily/weekly)
extract_shortages = PythonOperator(
    task_id='extract_fda_shortages',
    python_callable=extract_openfda,
    op_kwargs={'endpoint': 'drug/drugshortages.json'},
    dag=dag,
)

extract_recalls = PythonOperator(
    task_id='extract_fda_recalls',
    python_callable=extract_openfda,
    op_kwargs={'endpoint': 'drug/enforcement.json'},
    dag=dag,
)

extract_ndc = PythonOperator(
    task_id='extract_fda_ndc',
    python_callable=extract_openfda,
    op_kwargs={'endpoint': 'drug/ndc.json'},
    dag=dag,
)

extract_orangebook = PythonOperator(
    task_id='extract_fda_orangebook',
    python_callable=extract_openfda,
    op_kwargs={'endpoint': 'drug/orangebook.json'},
    dag=dag,
)

extract_drugsfda = PythonOperator(
    task_id='extract_fda_drugsfda',
    python_callable=extract_openfda,
    op_kwargs={'endpoint': 'drug/drugsfda.json'},
    dag=dag,
)

# Group 2: NLM APIs
extract_rxnorm = PythonOperator(
    task_id='extract_rxnorm',
    python_callable=extract_rxnorm_updates,
    dag=dag,
)

extract_dailymed = PythonOperator(
    task_id='extract_dailymed',
    python_callable=extract_dailymed_updates,
    dag=dag,
)

extract_unii = PythonOperator(
    task_id='extract_unii',
    python_callable=extract_openfda,
    op_kwargs={'endpoint': 'other/unii.json'},
    dag=dag,
)

# Group 3: Normalize and join
normalize_drugs = PythonOperator(
    task_id='normalize_drug_identifiers',
    python_callable=normalize_to_rxcui,
    dag=dag,
)

# Group 4: Load
load_to_warehouse = PythonOperator(
    task_id='load_to_warehouse',
    python_callable=load_warehouse,
    dag=dag,
)

# Dependencies
[extract_shortages, extract_recalls, extract_ndc,
 extract_orangebook, extract_drugsfda,
 extract_rxnorm, extract_dailymed, extract_unii] >> normalize_drugs
normalize_drugs >> load_to_warehouse
```

### Recommended Scheduling
| API | Frequency | Rationale |
|-----|-----------|-----------|
| Drug Shortages | Daily | Shortage status changes frequently |
| Recall Enforcement | Weekly | FDA updates weekly |
| NDC Directory | Daily | New products listed daily |
| Orange Book | Monthly | Monthly update cycle |
| Drugs@FDA | Daily | Daily Mon-Fri updates |
| RxNorm | Monthly | Monthly release cycle |
| DailyMed | Daily | Frequent label updates |
| UNII | Weekly | Periodic updates |
| ClinicalTrials | Daily | New studies registered daily |
| PatentsView | Weekly | Patent grants weekly |

### Key Design Principles
1. **Idempotent extraction**: Each run produces the same output for the same input
2. **Incremental loading**: Track high-water marks per endpoint
3. **Rate limit management**: Respect API limits with throttling/backoff
4. **Schema evolution**: Handle field changes gracefully
5. **Dead letter queue**: Capture failed records for reprocessing
6. **Data lineage**: Track provenance of each record
7. **Bulk download fallback**: Use bulk downloads for initial load, delta API calls for updates

---

## 19. Drug Name Normalization Best Practices (RxCUI Mapping)

### The Problem
Each API uses different identifiers:
| Source | Primary Identifier |
|--------|--------------------|
| openFDA | `openfda.pharm_class_epc`, harmonized RxCUI |
| NDC Directory | `product_ndc` |
| Orange Book | `product_number`, `application_number` |
| Drugs@FDA | `application_number` |
| RxNorm | `rxcui` |
| DailyMed | `set_id`, `spl_id` |
| UNII | `unii` code |
| PatentsView | Patent number (no direct drug ID) |

### Normalization Strategy

#### Step 1: Establish RxCUI as the Canonical Key
```
All sources → RxCUI (RxNorm Concept Unique Identifier)
```

#### Step 2: Build a Mapping Table
```sql
CREATE TABLE drug_identifier_map (
    rxcui          VARCHAR(20) PRIMARY KEY,
    ndc            VARCHAR(11),
    application_no VARCHAR(20),    -- NDA/ANDA
    unii           VARCHAR(10),
    generic_name   TEXT,
    brand_name     TEXT,
    ingredient_name TEXT,
    dose_form      TEXT,
    strength       TEXT,
    source         TEXT,
    last_updated   TIMESTAMP
);
```

#### Step 3: Mapping Paths
```
NDC → RxCUI:
  openFDA NDC endpoint (openfda.rxcui)
  RxNorm /ndcproperties endpoint
  RxNorm /relatedndc endpoint

Application Number → RxCUI:
  openFDA Drugs@FDA (openfda.rxcui)
  openFDA Orange Book → NDC → RxCUI

Generic Name → RxCUI:
  RxNorm /rxcui?name={name}
  RxNorm /approximateTerm (fuzzy matching)

UNII → RxCUI:
  RxNorm /rxcui?idtype=UNII&id={unii}

Brand Name → RxCUI:
  RxNorm /rxcui?name={brand}
  RxNorm /rxcui/{rxcui}/proprietary
```

#### Step 4: Name Normalization Rules
1. **Lowercase and trim** all drug names before matching
2. **Strip suffixes** (e.g., "Tablet", "Capsule", "Solution")
3. **Handle salt forms**: Map to active moiety when possible
4. **Fuzzy matching**: Use RxNorm `approximateTerm` for misspellings
5. **Multi-ingredient drugs**: Parse combination products into components
6. **Abbreviation expansion**: Standardize common abbreviations (HCl → Hydrochloride)

#### Step 5: Validation
- Cross-reference mapped RxCUIs against RxNorm's `/rxcui/{rxcui}/allrelated` to verify relationships
- Validate NDC format (10-11 digits, proper segment structure)
- Check for orphaned identifiers (no RxCUI mapping found)

### openFDA Harmonization
openFDA already provides harmonized fields in the `openfda` object:
```json
{
  "openfda": {
    "application_number": ["NDA012345"],
    "brand_name": ["Aspirin"],
    "generic_name": ["aspirin"],
    "manufacturer_name": ["Company X"],
    "nui": ["N0000175671"],
    "package_ndc": ["0000-0000-00"],
    "pharm_class_epc": ["Nonsteroidal Anti-inflammatory Drug [EPC]"],
    "product_ndc": ["0000-0000"],
    "product_type": ["HUMAN PRESCRIPTION DRUG"],
    "route": ["ORAL"],
    "rxcui": ["1191"],
    "spl_id": ["uuid-here"],
    "spl_set_id": ["uuid-here"],
    "substance_name": ["aspirin"],
    "unii": ["R16CO5Y76E"]
  }
}
```

### Recommended Normalization Pipeline
```
1. Ingest raw data from each API
2. Extract available identifiers (NDC, name, application#, UNII)
3. Query RxNorm API to resolve RxCUI for each identifier
4. Cache RxCUI mappings locally (refresh monthly)
5. Join all datasets on RxCUI
6. Build unified drug master record:
   - RxCUI
   - Generic name (RxNorm preferred)
   - Brand names (all sources)
   - NDCs (all packages)
   - UNII codes
   - Application numbers
   - Therapeutic classes
   - Manufacturers
7. Store in data warehouse with full audit trail
```

---

## Appendix: API Quick Reference Card

| API | Base URL | Auth | Format | Rate Limit | Update Freq |
|-----|----------|------|--------|-----------|-------------|
| openFDA (all) | `api.fda.gov` | Optional key | JSON | 120/min (5K/day) | Varies |
| Drug Shortages | `/drug/drugshortages.json` | None | JSON | Same | Daily |
| Recall Enforcement | `/drug/enforcement.json` | None | JSON | Same | Weekly |
| NDC Directory | `/drug/ndc.json` | None | JSON | Same | Daily |
| Orange Book | `/drug/orangebook.json` | None | JSON | Same | Monthly |
| Drugs@FDA | `/drug/drugsfda.json` | None | JSON | Same | Daily |
| Drug Labeling | `/drug/label.json` | None | JSON | Same | Weekly |
| Adverse Events | `/drug/event.json` | None | JSON | Same | Quarterly |
| UNII | `/other/unii.json` | None | JSON | Same | Weekly |
| RxNorm | `rxnav.nlm.nih.gov/REST/` | None | JSON/XML | Reasonable use | Monthly |
| RxClass | `rxnav.nlm.nih.gov/REST/rxclass/` | None | JSON/XML | Reasonable use | Monthly |
| DailyMed | `dailymed.nlm.nih.gov/dailymed/services/v2/` | None | JSON | Reasonable use | Daily |
| ClinicalTrials | `clinicaltrials.gov/api/v2/` | None | JSON | Reasonable use | Daily |
| PatentsView | `api.patentsview.org/` | API key | JSON | 100/min | Weekly |
| EMA | No API (web/Excel) | N/A | Excel | N/A | Varies |
| WHO EML | No API (web/Excel) | N/A | Excel/PDF | N/A | Biennial |
| Warning Letters | No API (web) | N/A | HTML | N/A | Varies |
| Form 483 | No API (FOIA) | N/A | N/A | N/A | N/A |
| Import Alerts | No API (web) | N/A | HTML | N/A | Varies |
