import json
import logging
import uuid

import pytest

from utils.api_client import APIClient
from utils.auth import get_auth_token
from utils.config import tenantId
from utils.data_loader import load_payload
from utils.request_info import get_request_info

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@pytest.mark.order(1)
@pytest.mark.boundary
def test_boundary_hierarchy_create():
    token = get_auth_token("user")
    client = APIClient(token=token)

    hierarchy_type = f"TEST_{uuid.uuid4().hex[:8].upper()}"

    payload = load_payload("boundary_hierarchy", "create_hierarchy.json")
    payload["RequestInfo"] = get_request_info(token)
    payload["BoundaryHierarchy"]["tenantId"] = tenantId
    payload["BoundaryHierarchy"]["hierarchyType"] = hierarchy_type

    response = client.post("/boundary-service/boundary-hierarchy-definition/_create", payload)

    assert response.status_code == 202, f"Boundary hierarchy creation failed: {response.text}"

    data = response.json()
    assert "BoundaryHierarchy" in data
    assert data["BoundaryHierarchy"][0]["hierarchyType"] == hierarchy_type

    logger.info("="*80)
    logger.info("TEST 01 - BOUNDARY HIERARCHY CREATE - RESPONSE")
    logger.info("="*80)
    logger.info(f"Status Code: {response.status_code}")
    logger.info(f"Response Data:\n{json.dumps(data, indent=2)}")
    logger.info("="*80)

    print(f"Boundary hierarchy created successfully: {hierarchy_type}")

    with open("data/outputs/ids.txt", "w") as f:
        f.write(f"Hierarchy Type: {hierarchy_type}\n")


@pytest.mark.order(2)
@pytest.mark.boundary
def test_boundary_hierarchy_search():
    token = get_auth_token("user")
    client = APIClient(token=token)

    with open("data/outputs/ids.txt", "r") as f:
        for line in f:
            if line.startswith("Hierarchy Type:"):
                hierarchy_type = line.split(":")[1].strip()
                break

    payload = load_payload("boundary_hierarchy", "search_hierarchy.json")
    payload["RequestInfo"] = get_request_info(token)
    payload["BoundaryTypeHierarchySearchCriteria"]["tenantId"] = tenantId
    payload["BoundaryTypeHierarchySearchCriteria"]["hierarchyType"] = hierarchy_type

    response = client.post("/boundary-service/boundary-hierarchy-definition/_search?limit=10&offset=0", payload)

    assert response.status_code == 200, f"Boundary hierarchy search failed: {response.text}"

    data = response.json()
    assert "BoundaryHierarchy" in data
    assert len(data["BoundaryHierarchy"]) > 0
    assert data["BoundaryHierarchy"][0]["hierarchyType"] == hierarchy_type

    print(f"Boundary hierarchy found: {hierarchy_type}")


@pytest.mark.order(15)
@pytest.mark.boundary
def test_boundary_relationship_search():
    token = get_auth_token("user")
    client = APIClient(token=token)

    with open("data/outputs/ids.txt", "r") as f:
        for line in f:
            if line.startswith("Hierarchy Type:"):
                hierarchy_type = line.split(":")[1].strip()
                break

    payload = load_payload("boundary_relationships", "search_relationships.json")
    payload["RequestInfo"] = get_request_info(token)
    payload["BoundaryRelationshipSearchCriteria"]["tenantId"] = tenantId
    payload["BoundaryRelationshipSearchCriteria"]["hierarchyType"] = hierarchy_type

    url = f"/boundary-service/boundary-relationships/_search?tenantId={tenantId}&includeChildren=true&hierarchyType={hierarchy_type}"
    response = client.post(url, payload)

    assert response.status_code == 200, f"Boundary relationship search failed: {response.text}"

    data = response.json()
    assert "TenantBoundary" in data

    logger.info("="*80)
    logger.info("TEST 15 - BOUNDARY RELATIONSHIP SEARCH - RESPONSE")
    logger.info("="*80)
    logger.info(f"Status Code: {response.status_code}")
    logger.info(f"Response Data:\n{json.dumps(data, indent=2)}")
    logger.info("="*80)

    if data["TenantBoundary"] and len(data["TenantBoundary"]) > 0:
        boundary_count = len(data["TenantBoundary"][0].get("boundary", []))
        print(f"Boundary relationships found: {boundary_count} boundaries")
    else:
        print("No boundary relationships found yet")
