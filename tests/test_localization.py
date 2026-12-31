import pytest

from utils.api_client import APIClient
from utils.auth import get_auth_token
from utils.config import tenantId, locale, locale_french, locale_portuguese
from utils.data_loader import load_payload
from utils.request_info import get_request_info


@pytest.mark.order(3)
@pytest.mark.localization
def test_localization_upsert():
    token = get_auth_token("user")
    client = APIClient(token=token)

    with open("data/outputs/ids.txt", "r") as f:
        for line in f:
            if line.startswith("Hierarchy Type:"):
                hierarchy_type = line.split(":")[1].strip()
                break

    hierarchy_type_lower = hierarchy_type.lower()

    payload = load_payload("localization", "upsert_localization.json")
    payload["RequestInfo"] = get_request_info(token)
    payload["tenantId"] = tenantId
    payload["messages"] = [
        {
            "code": f"{hierarchy_type}_COUNTRY",
            "message": "Country",
            "module": f"hcm-boundary-{hierarchy_type_lower}",
            "locale": locale
        },
        {
            "code": f"{hierarchy_type}_PROVINCE",
            "message": "Province",
            "module": f"hcm-boundary-{hierarchy_type_lower}",
            "locale": locale
        },
        {
            "code": f"{hierarchy_type}_DISTRICT",
            "message": "Distrito",
            "module": f"hcm-boundary-{hierarchy_type_lower}",
            "locale": locale
        },
        {
            "code": f"{hierarchy_type}_POST ADMINISTRATIVE",
            "message": "Post administrative",
            "module": f"hcm-boundary-{hierarchy_type_lower}",
            "locale": locale
        },
        {
            "code": f"{hierarchy_type}_LOCALITY",
            "message": "Locality",
            "module": f"hcm-boundary-{hierarchy_type_lower}",
            "locale": locale
        },
        {
            "code": f"{hierarchy_type}_VILLAGE",
            "message": "Village",
            "module": f"hcm-boundary-{hierarchy_type_lower}",
            "locale": locale
        }
    ]

    response = client.post("/localization/messages/v1/_upsert", payload)

    assert response.status_code == 200, f"Localization upsert failed: {response.text}"

    data = response.json()
    assert "messages" in data
    assert len(data["messages"]) == 6

    print(f"Localization messages upserted successfully: {len(data['messages'])} messages")


@pytest.mark.order(4)
@pytest.mark.localization
def test_localization_search():
    token = get_auth_token("user")
    client = APIClient(token=token)

    with open("data/outputs/ids.txt", "r") as f:
        for line in f:
            if line.startswith("Hierarchy Type:"):
                hierarchy_type = line.split(":")[1].strip()
                break

    hierarchy_type_lower = hierarchy_type.lower()

    payload = load_payload("localization", "search_localization.json")
    payload["RequestInfo"] = get_request_info(token)

    url = f"/localization/messages/v1/_search?tenantId={tenantId}&locale={locale}&module=hcm-boundary-{hierarchy_type_lower}"
    response = client.post(url, payload)

    assert response.status_code == 200, f"Localization search failed: {response.text}"

    data = response.json()
    assert "messages" in data
    assert len(data["messages"]) > 0

    print(f"Localization messages found: {len(data['messages'])} messages")


@pytest.mark.order(12)
@pytest.mark.localization
def test_localization_search_french():
    token = get_auth_token("user")
    client = APIClient(token=token)

    with open("data/outputs/ids.txt", "r") as f:
        for line in f:
            if line.startswith("Hierarchy Type:"):
                hierarchy_type = line.split(":")[1].strip()
                break

    hierarchy_type_lower = hierarchy_type.lower()

    payload = load_payload("localization", "search_localization.json")
    payload["RequestInfo"] = get_request_info(token)

    url = f"/localization/messages/v1/_search?tenantId={tenantId}&locale={locale_french}&module=hcm-boundary-{hierarchy_type_lower}"
    response = client.post(url, payload)

    assert response.status_code == 200, f"French localization search failed: {response.text}"

    data = response.json()
    assert "messages" in data

    print(f"French localization messages found: {len(data['messages'])} messages")


@pytest.mark.order(13)
@pytest.mark.localization
def test_localization_search_portuguese():
    token = get_auth_token("user")
    client = APIClient(token=token)

    with open("data/outputs/ids.txt", "r") as f:
        for line in f:
            if line.startswith("Hierarchy Type:"):
                hierarchy_type = line.split(":")[1].strip()
                break

    hierarchy_type_lower = hierarchy_type.lower()

    payload = load_payload("localization", "search_localization.json")
    payload["RequestInfo"] = get_request_info(token)

    url = f"/localization/messages/v1/_search?tenantId={tenantId}&locale={locale_portuguese}&module=hcm-boundary-{hierarchy_type_lower}"
    response = client.post(url, payload)

    assert response.status_code == 200, f"Portuguese localization search failed: {response.text}"

    data = response.json()
    assert "messages" in data

    print(f"Portuguese localization messages found: {len(data['messages'])} messages")


@pytest.mark.order(14)
@pytest.mark.localization
def test_localization_search_english():
    token = get_auth_token("user")
    client = APIClient(token=token)

    with open("data/outputs/ids.txt", "r") as f:
        for line in f:
            if line.startswith("Hierarchy Type:"):
                hierarchy_type = line.split(":")[1].strip()
                break

    hierarchy_type_lower = hierarchy_type.lower()

    payload = load_payload("localization", "search_localization.json")
    payload["RequestInfo"] = get_request_info(token)

    url = f"/localization/messages/v1/_search?tenantId={tenantId}&locale={locale}&module=hcm-boundary-{hierarchy_type_lower}"
    response = client.post(url, payload)

    assert response.status_code == 200, f"English localization search failed: {response.text}"

    data = response.json()
    assert "messages" in data
    assert len(data["messages"]) > 0

    print(f"English localization messages found: {len(data['messages'])} messages")
