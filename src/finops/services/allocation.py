"""Cost allocation and tag-governance analytics."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from finops.models import CloudResource

SUPPORTED_DIMENSIONS = {
    "service",
    "region",
    "enterprise_project",
    "environment",
    "owner",
    "cost_center",
    "product",
}


# Allocation attributes that may be carried either as an inventory field or as a cloud tag.
TAG_KEYS = {
    "owner": "owner",
    "cost_center": "cost-center",
    "environment": "environment",
    "product": "product",
}
REQUIRED_ALLOCATION_DIMENSIONS = ("owner", "cost_center", "environment", "product")


def attribute_value(resource: CloudResource, dimension: str) -> str:
    """Effective value of an allocation attribute: the inventory field, else its tag.

    Tag governance already accepted a tag in place of an empty inventory field, but
    allocation, coverage and budget scopes read only the field. A resource tagged
    ``product=Commerce`` was therefore tag-compliant (no remediation raised) yet
    reported as unallocated and outside the Commerce budget.
    """

    value = getattr(resource, dimension)
    if hasattr(value, "value"):
        value = value.value
    text = str(value).strip()
    if not text and dimension in TAG_KEYS:
        text = resource.tags.get(TAG_KEYS[dimension], "").strip()
    return text


def allocation_by(
    resources: Sequence[CloudResource], dimension: str
) -> dict[str, float]:
    if dimension not in SUPPORTED_DIMENSIONS:
        choices = ", ".join(sorted(SUPPORTED_DIMENSIONS))
        raise ValueError(
            f"Unsupported allocation dimension '{dimension}'. Use: {choices}"
        )
    allocated: defaultdict[str, float] = defaultdict(float)
    for resource in resources:
        key = attribute_value(resource, dimension) or "unallocated"
        allocated[key] += resource.monthly_cost
    return dict(sorted(allocated.items(), key=lambda item: item[1], reverse=True))


def allocation_coverage(resources: Sequence[CloudResource]) -> float:
    total_cost = sum(resource.monthly_cost for resource in resources)
    if total_cost <= 0:
        return 100.0
    allocated_cost = sum(
        resource.monthly_cost
        for resource in resources
        if all(attribute_value(resource, d) for d in REQUIRED_ALLOCATION_DIMENSIONS)
    )
    return round(allocated_cost / total_cost * 100, 2)


def tag_compliance(resource: CloudResource) -> tuple[bool, list[str]]:
    missing = [
        TAG_KEYS[dimension]
        for dimension in REQUIRED_ALLOCATION_DIMENSIONS
        if not attribute_value(resource, dimension)
    ]
    return not missing, missing
