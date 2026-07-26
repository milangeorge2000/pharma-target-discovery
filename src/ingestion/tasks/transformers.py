from __future__ import annotations

import hashlib
import logging
import re
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


def normalize_ndc(ndc: str) -> str:
    cleaned = re.sub(r"[^0-9]", "", ndc)
    if len(cleaned) == 9:
        return f"{cleaned[:5]}-{cleaned[5:7]}-{cleaned[7:]}"
    elif len(cleaned) == 11:
        return f"{cleaned[:5]}-{cleaned[5:9]}-{cleaned[9:]}"
    return ndc


def normalize_drug_name(name: str) -> str:
    name = name.strip().lower()
    name = re.sub(r"\s+", " ", name)
    name = re.sub(r"[^\w\s]", "", name)
    return name


def generate_event_id(entity_type: str, source: str, reference: str) -> str:
    raw = f"{entity_type}:{source}:{reference}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def parse_fda_date(date_str: str | None) -> datetime | None:
    if not date_str:
        return None
    formats = ["%Y%m%d", "%Y-%m-%d", "%m/%d/%Y", "%Y%m%d%H%M%S"]
    for fmt in formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return None


def transform_recall(record: dict[str, Any]) -> dict[str, Any]:
    openfda = record.get("openfda", {})
    ndc_codes = openfda.get("product_ndc", [])
    rxcuis = openfda.get("rxnorm", [])
    brand_names = openfda.get("brand_name", [])
    generic_names = openfda.get("generic_name", [])
    manufacturers = openfda.get("manufacturer_name", [])

    return {
        "event_id": generate_event_id("recall", "openfda", record.get("recall_number", "")),
        "recall_number": record.get("recall_number"),
        "recall_class": record.get("classification"),
        "reason": record.get("reason_for_recall"),
        "status": record.get("status"),
        "distribution": record.get("distribution_pattern"),
        "voluntary_mandated": record.get("voluntary_mandated"),
        "initial_firm_notification": record.get("initial_firm_notification"),
        "recalling_firm": record.get("recalling_firm"),
        "report_date": parse_fda_date(record.get("report_date")),
        "termination_date": parse_fda_date(record.get("termination_date")),
        "ndc_codes": [normalize_ndc(n) for n in ndc_codes],
        "rxcuis": rxcuis,
        "brand_names": brand_names,
        "generic_names": generic_names,
        "manufacturers": manufacturers,
        "source": "openfda_recall",
        "raw_text": f"{record.get('reason_for_recall', '')} {record.get('product_description', '')}",
    }


def transform_shortage(record: dict[str, Any]) -> dict[str, Any]:
    products = record.get("products", [])
    transformed_products = []
    for p in products:
        transformed_products.append({
            "ndc_code": normalize_ndc(p.get("ndc_number", "")),
            "ingredient": p.get("ingredient"),
            "strength": p.get("strength"),
            "dosage_form": p.get("dosage_form"),
        })

    return {
        "event_id": generate_event_id(
            "shortage", "openfda", record.get("drug_name", "") + str(record.get("created_at", ""))
        ),
        "drug_name": record.get("drug_name"),
        "generic_name": record.get("generic_name"),
        "company": record.get("company"),
        "status": record.get("current_status"),
        "shortage_reason": record.get("shortage_reason"),
        "estimated_resolution": record.get("estimated_resolution_date"),
        "created_at": parse_fda_date(record.get("created_at")),
        "updated_at": parse_fda_date(record.get("updated_at")),
        "products": transformed_products,
        "source": "openfda_shortage",
    }


def transform_warning_letter(record: dict[str, Any]) -> dict[str, Any]:
    openfda = record.get("openfda", {})
    return {
        "event_id": generate_event_id("warning_letter", "openfda", record.get("id", "")),
        "letter_id": record.get("id"),
        "issue_date": parse_fda_date(record.get("issue_date")),
        "company": openfda.get("manufacturer_name", [""])[0] if openfda.get("manufacturer_name") else None,
        "title": record.get("title"),
        "url": record.get("url"),
        "source": "openfda_warning_letter",
        "raw_text": record.get("title", ""),
    }


def transform_ndc(record: dict[str, Any]) -> dict[str, Any]:
    return {
        "ndc_code": normalize_ndc(record.get("product_ndc", "")),
        "proprietary_name": record.get("brand_name"),
        "non_proprietary_name": record.get("generic_name"),
        "dosage_form": record.get("dosage_form"),
        "route": record.get("route"),
        "marketing_status": record.get("marketing_status"),
        "labeler_name": record.get("labeler_name"),
        "strength_number": record.get("strength_number"),
        "strength_unit": record.get("strength_unit"),
        "product_type": record.get("product_type"),
        "source": "openfda_ndc",
    }


def batch_transform(records: list[dict[str, Any]], transform_fn) -> list[dict[str, Any]]:
    results = []
    for record in records:
        try:
            results.append(transform_fn(record))
        except Exception as e:
            logger.warning(f"Failed to transform record: {e}")
    return results
