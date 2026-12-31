import os
from dotenv import load_dotenv

load_dotenv(override=True)

BASE_URL = os.getenv("BASE_URL")
tenantId = os.getenv("TENANTID", "mz")
locale = os.getenv("LOCALE", "en_MZ")
locale_french = os.getenv("LOCALE_FRENCH", "fr_MZ")
locale_portuguese = os.getenv("LOCALE_PORTUGUESE", "pt_MZ")

search_limit = os.getenv("SEARCH_LIMIT", "100")
search_offset = os.getenv("SEARCH_OFFSET", "0")
hierarchyType = os.getenv("HIERARCHYTYPE")
boundaryCode = os.getenv("BOUNDARY_CODE")
boundaryType = os.getenv("BOUNDARY_TYPE")

if not BASE_URL:
    raise ValueError("BASE_URL not found in .env")

# Reusable pagination params
search_params = {
    "limit": search_limit,
    "offset": search_offset,
    "tenantId": tenantId,
}

# Service endpoints
SERVICE_BOUNDARY_HIERARCHY = os.getenv("SERVICE_BOUNDARY_HIERARCHY", "/boundary-service/boundary-hierarchy-definition")
SERVICE_BOUNDARY = os.getenv("SERVICE_BOUNDARY", "/boundary-service/boundary")
SERVICE_BOUNDARY_RELATIONSHIPS = os.getenv("SERVICE_BOUNDARY_RELATIONSHIPS", "/boundary-service/boundary-relationships")
SERVICE_BOUNDARY_MANAGEMENT = os.getenv("SERVICE_BOUNDARY_MANAGEMENT", "/boundary-management/v1")
SERVICE_LOCALIZATION = os.getenv("SERVICE_LOCALIZATION", "/localization/messages/v1")
SERVICE_FILESTORE = os.getenv("SERVICE_FILESTORE", "/filestore/v1/files")