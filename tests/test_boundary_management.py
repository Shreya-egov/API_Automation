import os
import subprocess
import time

import pytest
import requests as req_lib
from openpyxl import load_workbook

from utils.api_client import APIClient
from utils.auth import get_auth_token
from utils.config import tenantId, BASE_URL
from utils.data_loader import load_payload
from utils.request_info import get_request_info


LOG_TIMEOUT_SECONDS = 1800
API_RETRY_ATTEMPTS = 10
API_RETRY_DELAY = 15


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _read_id(key):
    with open("data/outputs/ids.txt", "r") as f:
        for line in f:
            if line.startswith(f"{key}:"):
                return line.split(":", 1)[1].strip()
    return None


def _update_id(key, value):
    with open("data/outputs/ids.txt", "r") as f:
        lines = f.readlines()
    with open("data/outputs/ids.txt", "w") as f:
        for line in lines:
            if not line.startswith(f"{key}:"):
                f.write(line)
        f.write(f"{key}: {value}\n")


def _prepare_template_for_upload(token):
    client = APIClient(token=token)

    file_store_id = _read_id("Generated FileStore ID")
    if not file_store_id:
        raise Exception("Generated FileStore ID not found in data/outputs/ids.txt")

    url = f"/filestore/v1/files/url?tenantId={tenantId}&fileStoreIds={file_store_id}"
    response = client.get(url)
    if response.status_code != 200:
        raise Exception(f"Failed to get download URL: {response.text}")

    download_url = response.json()["fileStoreIds"][0]["url"]

    print("  Downloading template from S3...")
    template_response = req_lib.get(download_url)
    with open("data/outputs/template_downloaded.xlsx", "wb") as f:
        f.write(template_response.content)

    template_wb = load_workbook("data/outputs/template_downloaded.xlsx")
    sample_wb = load_workbook("utils/sample_boundary.xlsx", data_only=True, read_only=True)

    template_ws = template_wb["Boundary Data"]
    sample_ws = sample_wb["Boundary Data"]

    data_rows = [row for row in sample_ws.iter_rows(min_row=2, values_only=True) if any(row)][:5]
    print(f"  Copying {len(data_rows)} data rows from sample to template...")

    for row_idx, row_data in enumerate(data_rows, start=2):
        for col_idx, value in enumerate(row_data, start=1):
            template_ws.cell(row=row_idx, column=col_idx, value=value)

    sample_wb.close()
    template_wb.save("data/outputs/sample_boundary.xlsx")
    template_wb.close()
    time.sleep(0.5)
    print("  Template prepared successfully")


def _get_boundary_management_pod():
    result = subprocess.run(
        ["kubectl", "get", "pods", "-n", "health", "--no-headers"],
        capture_output=True, text=True,
    )
    for line in result.stdout.splitlines():
        if "boundary-management" in line and "Running" in line:
            return line.split()[0]
    return None


def _wait_for_completion_in_logs(process_id, timeout=LOG_TIMEOUT_SECONDS):
    pod_name = _get_boundary_management_pod()
    if not pod_name:
        print("Could not find boundary-management pod — skipping log watch")
        return None

    print(f"Watching logs of pod: {pod_name}")
    proc = subprocess.Popen(
        ["kubectl", "logs", "-n", "health", pod_name, "-f", "--since=2m"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        bufsize=1,
    )

    start = time.time()
    detected_status = None
    try:
        for line in proc.stdout:
            elapsed = time.time() - start
            if elapsed > timeout:
                print(f"Log watch timed out after {timeout}s")
                break
            if process_id in line:
                if '"status":"completed"' in line:
                    detected_status = "completed"
                elif '"status":"failed"' in line:
                    detected_status = "failed"
                if detected_status:
                    print(f"Processing {detected_status} detected in logs after {elapsed:.0f}s")
                    break
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=2)
        except Exception:
            pass

    return detected_status


def _call_process_search(client, payload):
    for attempt in range(1, API_RETRY_ATTEMPTS + 1):
        try:
            response = client.post("/boundary-management/v1/_process-search", payload)
            if response.status_code == 200:
                return response
            print(f"  Attempt {attempt}: HTTP {response.status_code}, retrying in {API_RETRY_DELAY}s...")
        except (req_lib.exceptions.ConnectionError, req_lib.exceptions.Timeout) as e:
            print(f"  Attempt {attempt}: Connection error ({e}), retrying in {API_RETRY_DELAY}s...")
        time.sleep(API_RETRY_DELAY)
    pytest.fail(f"process-search failed after {API_RETRY_ATTEMPTS} attempts")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

@pytest.mark.order(5)
@pytest.mark.generate
def test_generate_data():
    token = get_auth_token("user")
    client = APIClient(token=token)

    hierarchy_type = _read_id("Hierarchy Type")

    payload = load_payload("boundary_management", "generate_data.json")
    payload["RequestInfo"] = get_request_info(token)
    payload["RequestInfo"]["userInfo"]["tenantId"] = tenantId

    url = f"/boundary-management/v1/_generate?tenantId={tenantId}&forceUpdate=true&hierarchyType={hierarchy_type}"
    response = client.post(url, payload)

    assert response.status_code == 200, f"Generate data failed: {response.text}"

    data = response.json()
    assert "ResourceDetails" in data

    resource_details = data["ResourceDetails"]
    generate_id = resource_details[0]["id"] if isinstance(resource_details, list) else resource_details["id"]

    print(f"Boundary data generation triggered: {generate_id}")
    _update_id("Generate ID", generate_id)


@pytest.mark.order(6)
@pytest.mark.generate
def test_generate_search():
    token = get_auth_token("user")
    client = APIClient(token=token)

    hierarchy_type = _read_id("Hierarchy Type")

    payload = load_payload("boundary_management", "generate_search.json")
    payload["RequestInfo"] = get_request_info(token)
    payload["RequestInfo"]["userInfo"]["tenantId"] = tenantId

    url = f"/boundary-management/v1/_generate-search?tenantId={tenantId}&hierarchyType={hierarchy_type}"
    max_attempts = 30
    wait_time = 2
    file_store_id = None

    print("Polling for file generation completion...")
    for attempt in range(max_attempts):
        response = client.post(url, payload)
        assert response.status_code == 200, f"Generate search failed: {response.text}"

        data = response.json()
        assert "GeneratedResource" in data

        if len(data["GeneratedResource"]) > 0:
            resource = data["GeneratedResource"][0]
            status = resource.get("status")
            file_store_id = resource.get("fileStoreid")

            print(f"Attempt {attempt + 1}/{max_attempts}: Status={status}, FileStoreId={'Found' if file_store_id else 'Not yet'}")

            if file_store_id and status == "completed":
                print(f"File generation completed! FileStore ID: {file_store_id}")
                break
            elif status == "failed":
                pytest.fail(f"File generation failed with status: {status}")

        if attempt < max_attempts - 1:
            time.sleep(wait_time)
    else:
        pytest.fail(f"File generation did not complete within {max_attempts * wait_time} seconds")

    _update_id("Generated FileStore ID", file_store_id)


@pytest.mark.order(7)
@pytest.mark.file_operations
def test_file_download():
    token = get_auth_token("user")
    client = APIClient(token=token)

    file_store_id = _read_id("Generated FileStore ID")
    if not file_store_id:
        pytest.skip("No generated file store ID found")

    url = f"/filestore/v1/files/url?tenantId={tenantId}&fileStoreIds={file_store_id}"
    response = client.get(url)

    assert response.status_code == 200, f"File download URL retrieval failed: {response.text}"

    data = response.json()
    assert "fileStoreIds" in data
    assert len(data["fileStoreIds"]) > 0

    download_url = data["fileStoreIds"][0]["url"]
    print(f"File download URL retrieved: {download_url[:100]}...")


@pytest.mark.order(8)
@pytest.mark.file_operations
def test_file_upload():
    token = get_auth_token("user")

    sample_file = "data/outputs/sample_boundary.xlsx"

    print("\nPreparing template for upload...")
    try:
        _prepare_template_for_upload(token)
    except Exception as e:
        pytest.skip(f"Could not prepare template: {e}")

    data = {
        "tenantId": tenantId,
        "module": "HCM-ADMIN-CONSOLE",
    }
    headers = {"Authorization": f"Bearer {token}"}

    print(f"Uploading file: {sample_file}")
    print(f"File size: {os.path.getsize(sample_file)} bytes")

    MAX_UPLOAD_RETRIES = 5
    UPLOAD_RETRY_DELAY = 10
    response = None
    for attempt in range(1, MAX_UPLOAD_RETRIES + 1):
        files = {
            "file": (
                os.path.basename(sample_file),
                open(sample_file, "rb"),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        }
        try:
            response = req_lib.post(
                f"{BASE_URL}/filestore/v1/files",
                files=files,
                data=data,
                headers=headers,
                verify=False,
            )
        finally:
            files["file"][1].close()

        print(f"Attempt {attempt}: status {response.status_code}")
        if response.status_code in [200, 201]:
            break
        print(f"  Upload failed (S3 error), retrying in {UPLOAD_RETRY_DELAY}s...")
        time.sleep(UPLOAD_RETRY_DELAY)

    print(f"Response body: {response.text}")
    assert response.status_code in [200, 201], f"File upload failed after {MAX_UPLOAD_RETRIES} attempts: {response.text}"

    resp_data = response.json()
    file_store_id = resp_data["files"][0]["fileStoreId"]
    print(f"File uploaded successfully: {file_store_id}")
    _update_id("Uploaded FileStore ID", file_store_id)


@pytest.mark.order(9)
@pytest.mark.process
def test_process_data():
    token = get_auth_token("user")
    client = APIClient(token=token)

    hierarchy_type = _read_id("Hierarchy Type")
    file_store_id = _read_id("Uploaded FileStore ID")

    if not hierarchy_type or not file_store_id:
        pytest.skip("Missing required IDs (hierarchy type or file store ID)")

    payload = load_payload("boundary_management", "process_data.json")
    payload["RequestInfo"] = get_request_info(token)
    payload["RequestInfo"]["userInfo"]["tenantId"] = tenantId
    payload["ResourceDetails"]["tenantId"] = tenantId
    payload["ResourceDetails"]["fileStoreId"] = file_store_id
    payload["ResourceDetails"]["hierarchyType"] = hierarchy_type

    response = client.post("/boundary-management/v1/_process", payload)

    assert response.status_code == 200, f"Process data failed: {response.text}"

    data = response.json()
    assert "ResourceDetails" in data

    resource_details = data["ResourceDetails"]
    process_id = resource_details[0]["id"] if isinstance(resource_details, list) else resource_details["id"]

    print(f"Boundary data processing triggered: {process_id}")
    _update_id("Process ID", process_id)


@pytest.mark.order(10)
@pytest.mark.process
def test_process_search():
    token = get_auth_token("user")
    client = APIClient(token=token)

    process_id = _read_id("Process ID")
    if not process_id:
        pytest.skip("No process ID found")

    payload = load_payload("boundary_management", "process_search.json")
    payload["RequestInfo"] = get_request_info(token)
    payload["RequestInfo"]["userInfo"]["tenantId"] = tenantId
    payload["SearchCriteria"]["id"] = [process_id]
    payload["SearchCriteria"]["tenantId"] = tenantId

    detected = _wait_for_completion_in_logs(process_id)

    if detected is None:
        # kubectl unavailable — fall back to API polling
        print("kubectl unavailable, polling process-search API...")
        terminal = {"completed", "failed", "invalid_file"}
        for attempt in range(1, 61):
            response = _call_process_search(client, payload)
            data = response.json()
            if "ResourceDetails" in data and len(data["ResourceDetails"]) > 0:
                status = data["ResourceDetails"][0]["status"].lower()
                print(f"Poll {attempt}/60: status={status}")
                if status in terminal:
                    detected = status
                    break
            time.sleep(10)
        else:
            pytest.fail("Processing did not complete within API polling timeout (10 min)")

    print("Fetching final status from API...")
    response = _call_process_search(client, payload)
    data = response.json()
    assert "ResourceDetails" in data and len(data["ResourceDetails"]) > 0

    status = data["ResourceDetails"][0]["status"].lower()
    print(f"Final process status: {status}")
    assert status == "completed", f"Processing ended with status: {status}"

    processed_filestore_id = (
        data["ResourceDetails"][0].get("processedFilestoreId")
        or data["ResourceDetails"][0].get("processedFileStoreId")
    )
    assert processed_filestore_id, "No processedFilestoreId in response"
    print(f"Processed file store ID: {processed_filestore_id}")

    _update_id("Processed FileStore ID", processed_filestore_id)


@pytest.mark.order(11)
@pytest.mark.file_operations
def test_file_download_processed():
    token = get_auth_token("user")
    client = APIClient(token=token)

    file_store_id = _read_id("Processed FileStore ID")
    if not file_store_id:
        pytest.skip("No processed file store ID found")

    url = f"/filestore/v1/files/url?tenantId={tenantId}&fileStoreIds={file_store_id}"
    response = client.get(url)

    assert response.status_code == 200, f"Processed file download URL retrieval failed: {response.text}"

    data = response.json()
    assert "fileStoreIds" in data
    assert len(data["fileStoreIds"]) > 0

    download_url = data["fileStoreIds"][0]["url"]
    print(f"Processed file download URL retrieved: {download_url[:100]}...")
