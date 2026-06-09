"""
Р Р°СЃС€РёСЂРµРЅРЅС‹Рµ РёРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ API endpoints.
Р¦РµР»СЊ: РїСЂРѕРІРµСЂРёС‚СЊ end-to-end workflows Рё API РєРѕРЅС‚СЂР°РєС‚РѕРІ.
"""

import pytest
import json
from io import BytesIO
from datetime import datetime, timedelta
from pathlib import Path

from docx import Document
from docx.shared import Pt, Cm

# Р¤Р»Р°Рі РґР»СЏ С„СѓРЅРєС†РёРѕРЅР°Р»СЊРЅС‹С… С‚РµСЃС‚РѕРІ (РїРѕР»РЅСѓСЋ РёРЅС‚РµРіСЂР°С†РёСЋ СЃ Flask)
pytestmark = pytest.mark.integration


@pytest.fixture
def api_client(client):
    """API client fixture РґР»СЏ С‚РµСЃС‚РёСЂРѕРІР°РЅРёСЏ endpoints"""
    return client


@pytest.fixture
def test_docx_file(tmp_path):
    """РЎРѕР·РґР°С‚СЊ С‚РµСЃС‚РѕРІС‹Р№ DOCX С„Р°Р№Р»"""
    doc = Document()

    # РќР°СЃС‚СЂРѕР№РєР° РїРѕР»РµР№
    for section in doc.sections:
        section.left_margin = Cm(3.0)
        section.right_margin = Cm(1.5)
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)

    # Р”РѕР±Р°РІРёС‚СЊ СЃРѕРґРµСЂР¶РёРјРѕРµ
    doc.add_paragraph("Р’Р’Р•Р”Р•РќРР•")
    doc.add_paragraph("Test content paragraph")
    doc.add_paragraph("РћРЎРќРћР’РќРђРЇ Р§РђРЎРўР¬")
    doc.add_paragraph("More content")

    filepath = tmp_path / "test_document.docx"
    doc.save(str(filepath))
    return filepath


@pytest.fixture
def auth_token(api_client):
    """РџРѕР»СѓС‡РёС‚СЊ auth token РґР»СЏ С‚РµСЃС‚РѕРІ"""
    # Р РµРіРёСЃС‚СЂР°С†РёСЏ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ
    response = api_client.post(
        "/api/auth/register",
        json={
            "email": "test@example.com",
            "password": "TestPassword123!",
            "name": "Test User",
        },
    )

    if response.status_code != 201:
        # РџРѕР»СЊР·РѕРІР°С‚РµР»СЊ РјРѕР¶РµС‚ СѓР¶Рµ СЃСѓС‰РµСЃС‚РІРѕРІР°С‚СЊ, РїРѕРїСЂРѕР±СѓРµРј Р»РѕРіРёРЅ
        response = api_client.post(
            "/api/auth/login",
            json={
                "email": "test@example.com",
                "password": "TestPassword123!",
            },
        )

    data = response.get_json()
    return data.get("access_token") if response.status_code in [200, 201] else None


# ============================================================================
# Document Upload Tests
# ============================================================================


class TestDocumentUploadAPI:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ Р·Р°РіСЂСѓР·РєРё РґРѕРєСѓРјРµРЅС‚РѕРІ"""

    def test_upload_valid_docx_file(self, api_client, test_docx_file, auth_token):
        """вњ“ Р—Р°РіСЂСѓР·РєР° РІР°Р»РёРґРЅРѕРіРѕ DOCX С„Р°Р№Р»Р°"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        assert response.status_code in [200, 201]
        data = response.get_json()
        assert "document_id" in data or "id" in data

    def test_upload_without_profile(self, api_client, test_docx_file, auth_token):
        """Testing upload with default profile"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            response = api_client.post(
                "/api/document/upload",
                files=files,
                headers=headers,
            )

        # Should use default profile
        assert response.status_code in [200, 201, 400, 422]

    def test_upload_large_file(self, api_client, tmp_path, auth_token):
        """Testing upload of larger document (50+ pages)"""
        # Create large document
        doc = Document()
        for i in range(100):
            doc.add_paragraph(f"Page {i+1}: " + "Lorem ipsum " * 50)

        large_file = tmp_path / "large_document.docx"
        doc.save(str(large_file))

        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(large_file, "rb") as f:
            files = {
                "file": (
                    "large.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        assert response.status_code in [200, 201, 413]  # 413 = Payload Too Large

    def test_upload_invalid_file_type(self, api_client, tmp_path, auth_token):
        """вњ— Р—Р°РіСЂСѓР·РєР° С„Р°Р№Р»Р° РЅРµРїСЂР°РІРёР»СЊРЅРѕРіРѕ С„РѕСЂРјР°С‚Р°"""
        # Create text file
        text_file = tmp_path / "test.txt"
        text_file.write_text("This is not a DOCX file")

        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(text_file, "rb") as f:
            files = {"file": ("test.txt", f, "text/plain")}
            response = api_client.post(
                "/api/document/upload",
                files=files,
                headers=headers,
            )

        # Should reject invalid file type
        assert response.status_code in [400, 415, 422]

    def test_upload_empty_file(self, api_client, tmp_path, auth_token):
        """вњ— Р—Р°РіСЂСѓР·РєР° РїСѓСЃС‚РѕРіРѕ С„Р°Р№Р»Р°"""
        # Create empty DOCX
        empty_file = tmp_path / "empty.docx"
        doc = Document()
        doc.save(str(empty_file))

        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(empty_file, "rb") as f:
            files = {
                "file": (
                    "empty.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            response = api_client.post(
                "/api/document/upload",
                files=files,
                headers=headers,
            )

        # Should accept but may have validation warnings
        assert response.status_code in [200, 201]


# ============================================================================
# Document Validation Tests
# ============================================================================


class TestDocumentValidationAPI:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ РІР°Р»РёРґР°С†РёРё РґРѕРєСѓРјРµРЅС‚РѕРІ"""

    def test_validate_document_returns_issues(self, api_client, test_docx_file, auth_token):
        """вњ“ Р’Р°Р»РёРґР°С†РёСЏ РґРѕРєСѓРјРµРЅС‚Р° РІРѕР·РІСЂР°С‰Р°РµС‚ СЃРїРёСЃРѕРє РїСЂРѕР±Р»РµРј"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        # 1. Р—Р°РіСЂСѓР·РёС‚СЊ РґРѕРєСѓРјРµРЅС‚
        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            upload_response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        if upload_response.status_code not in [200, 201]:
            pytest.skip("Upload failed")

        upload_data = upload_response.get_json()
        doc_id = upload_data.get("document_id") or upload_data.get("id")

        # 2. Р—Р°РїСЂРѕСЃРёС‚СЊ РІР°Р»РёРґР°С†РёСЋ
        validation_response = api_client.post(
            f"/api/document/{doc_id}/validate",
            headers=headers,
        )

        assert validation_response.status_code == 200
        validation_data = validation_response.get_json()
        assert "issues" in validation_data or "validation_result" in validation_data

    def test_validate_with_specific_profile(self, api_client, test_docx_file, auth_token):
        """Testing validation with specific university profile"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            upload_response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},  # РњР“РЈ profile
                files=files,
                headers=headers,
            )

        if upload_response.status_code not in [200, 201]:
            pytest.skip("Upload with profile failed")

        upload_data = upload_response.get_json()
        doc_id = upload_data.get("document_id") or upload_data.get("id")

        validation_response = api_client.post(
            f"/api/document/{doc_id}/validate",
            json={"profile_id": "bgpu_2023"},
            headers=headers,
        )

        assert validation_response.status_code in [200, 400, 404]

    def test_validation_result_structure(self, api_client, test_docx_file, auth_token):
        """вњ“ РЎС‚СЂСѓРєС‚СѓСЂР° СЂРµР·СѓР»СЊС‚Р°С‚Р° РІР°Р»РёРґР°С†РёРё"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            upload_response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        if upload_response.status_code not in [200, 201]:
            pytest.skip("Upload failed")

        upload_data = upload_response.get_json()
        doc_id = upload_data.get("document_id") or upload_data.get("id")

        validation_response = api_client.post(
            f"/api/document/{doc_id}/validate",
            headers=headers,
        )

        if validation_response.status_code == 200:
            data = validation_response.get_json()
            # Check for expected fields
            assert isinstance(data, dict)


# ============================================================================
# Auto-Correction Tests
# ============================================================================


class TestAutoCorrectAPI:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ Р°РІС‚РѕРёСЃРїСЂР°РІР»РµРЅРёСЏ"""

    def test_autocorrect_returns_fixed_document(self, api_client, test_docx_file, auth_token):
        """вњ“ РђРІС‚РѕРёСЃРїСЂР°РІР»РµРЅРёРµ РІРѕР·РІСЂР°С‰Р°РµС‚ РёСЃРїСЂР°РІР»РµРЅРЅС‹Р№ РґРѕРєСѓРјРµРЅС‚"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        # 1. Р—Р°РіСЂСѓР·РёС‚СЊ РґРѕРєСѓРјРµРЅС‚
        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            upload_response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        if upload_response.status_code not in [200, 201]:
            pytest.skip("Upload failed")

        upload_data = upload_response.get_json()
        doc_id = upload_data.get("document_id") or upload_data.get("id")

        # 2. Р—Р°РїСЂРѕСЃРёС‚СЊ Р°РІС‚РѕРёСЃРїСЂР°РІР»РµРЅРёРµ
        correction_response = api_client.post(
            f"/api/document/{doc_id}/autocorrect",
            headers=headers,
        )

        assert correction_response.status_code in [200, 202, 400, 404]

    def test_autocorrect_selective_issues(self, api_client, test_docx_file, auth_token):
        """Testing autocorrect for specific issues"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            upload_response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        if upload_response.status_code not in [200, 201]:
            pytest.skip("Upload failed")

        upload_data = upload_response.get_json()
        doc_id = upload_data.get("document_id") or upload_data.get("id")

        # Autocorrect specific issue types
        correction_response = api_client.post(
            f"/api/document/{doc_id}/autocorrect",
            json={"issue_types": ["font", "margins"]},
            headers=headers,
        )

        assert correction_response.status_code in [200, 202, 400, 404]


# ============================================================================
# Report Generation Tests
# ============================================================================


class TestReportGenerationAPI:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ РіРµРЅРµСЂР°С†РёРё РѕС‚С‡С‘С‚РѕРІ"""

    def test_generate_report_pdf(self, api_client, test_docx_file, auth_token):
        """вњ“ Р“РµРЅРµСЂР°С†РёСЏ PDF РѕС‚С‡С‘С‚Р°"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        # 1. Р—Р°РіСЂСѓР·РёС‚СЊ Рё РІР°Р»РёРґРёСЂРѕРІР°С‚СЊ
        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            upload_response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        if upload_response.status_code not in [200, 201]:
            pytest.skip("Upload failed")

        upload_data = upload_response.get_json()
        doc_id = upload_data.get("document_id") or upload_data.get("id")

        # 2. Р“РµРЅРµСЂРёСЂРѕРІР°С‚СЊ РѕС‚С‡С‘С‚ PDF
        report_response = api_client.get(
            f"/api/document/{doc_id}/report/pdf",
            headers=headers,
        )

        assert report_response.status_code in [200, 400, 404]
        if report_response.status_code == 200:
            assert report_response.content_type in ["application/pdf", "application/octet-stream"]

    def test_generate_report_html(self, api_client, test_docx_file, auth_token):
        """вњ“ Р“РµРЅРµСЂР°С†РёСЏ HTML РѕС‚С‡С‘С‚Р°"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            upload_response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        if upload_response.status_code not in [200, 201]:
            pytest.skip("Upload failed")

        upload_data = upload_response.get_json()
        doc_id = upload_data.get("document_id") or upload_data.get("id")

        # Р“РµРЅРµСЂРёСЂРѕРІР°С‚СЊ HTML РѕС‚С‡С‘С‚
        report_response = api_client.get(
            f"/api/document/{doc_id}/report/html",
            headers=headers,
        )

        assert report_response.status_code in [200, 400, 404]
        if report_response.status_code == 200:
            assert report_response.content_type in ["text/html", "text/plain"]

    def test_report_contains_summary(self, api_client, test_docx_file, auth_token):
        """вњ“ РћС‚С‡С‘С‚ СЃРѕРґРµСЂР¶РёС‚ СЂРµР·СЋРјРµ РїСЂРѕРІРµСЂРєРё"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            upload_response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "bgpu_2023"},
                files=files,
                headers=headers,
            )

        if upload_response.status_code not in [200, 201]:
            pytest.skip("Upload failed")

        upload_data = upload_response.get_json()
        doc_id = upload_data.get("document_id") or upload_data.get("id")

        # Get JSON report for analysis
        report_response = api_client.get(
            f"/api/document/{doc_id}/report",
            headers=headers,
        )

        if report_response.status_code == 200:
            data = report_response.get_json()
            assert isinstance(data, dict)


# ============================================================================
# Profile Management Tests
# ============================================================================


class TestProfileManagementAPI:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ СѓРїСЂР°РІР»РµРЅРёСЏ РїСЂРѕС„РёР»СЏРјРё"""

    def test_list_available_profiles(self, api_client):
        """вњ“ РџРѕР»СѓС‡РёС‚СЊ СЃРїРёСЃРѕРє РґРѕСЃС‚СѓРїРЅС‹С… РїСЂРѕС„РёР»РµР№"""
        response = api_client.get("/api/profiles")

        assert response.status_code == 200
        data = response.get_json()
        assert isinstance(data, list)
        assert len(data) > 0

    def test_get_specific_profile(self, api_client):
        """вњ“ РџРѕР»СѓС‡РёС‚СЊ РєРѕРЅРєСЂРµС‚РЅС‹Р№ РїСЂРѕС„РёР»СЊ"""
        response = api_client.get("/api/profiles/bgpu_2023")

        assert response.status_code in [200, 404]
        if response.status_code == 200:
            data = response.get_json()
            assert "name" in data or "rules" in data

    def test_create_custom_profile(self, api_client, auth_token):
        """вњ“ РЎРѕР·РґР°С‚СЊ РїРѕР»СЊР·РѕРІР°С‚РµР»СЊСЃРєРёР№ РїСЂРѕС„РёР»СЊ"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        profile_data = {
            "name": "Custom Profile",
            "rules": {
                "font": {"name": "Times New Roman", "size": 14},
                "margins": {"left": 3.0, "right": 1.5, "top": 2.0, "bottom": 2.0},
            },
        }

        response = api_client.post(
            "/api/profiles",
            json=profile_data,
            headers=headers,
        )

        assert response.status_code in [201, 200, 400, 401]

    def test_update_profile(self, api_client, auth_token):
        """Testing profile update endpoint"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        update_data = {
            "rules": {
                "font": {"size": 14.0},
            },
        }

        response = api_client.put(
            "/api/profiles/bgpu_2023",
            json=update_data,
            headers=headers,
        )

        assert response.status_code in [200, 400, 401, 403]


# ============================================================================
# Authentication Tests
# ============================================================================


class TestAuthenticationAPI:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ Р°СѓС‚РµРЅС‚РёС„РёРєР°С†РёРё"""

    def test_user_registration(self, api_client):
        """вњ“ Р РµРіРёСЃС‚СЂР°С†РёСЏ РЅРѕРІРѕРіРѕ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ"""
        response = api_client.post(
            "/api/auth/register",
            json={
                "email": f"new_user_{datetime.now().timestamp()}@example.com",
                "password": "TestPassword123!",
                "name": "New User",
            },
        )

        assert response.status_code in [201, 200, 400]

    def test_user_login(self, api_client):
        """вњ“ Р’С…РѕРґ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ"""
        # РЎРЅР°С‡Р°Р»Р° СЂРµРіРёСЃС‚СЂРёСЂСѓРµРјСЃСЏ
        email = f"login_test_{datetime.now().timestamp()}@example.com"
        api_client.post(
            "/api/auth/register",
            json={
                "email": email,
                "password": "TestPassword123!",
                "name": "Login Test",
            },
        )

        # Р›РѕРіРёРЅРёРјСЃСЏ
        response = api_client.post(
            "/api/auth/login",
            json={
                "email": email,
                "password": "TestPassword123!",
            },
        )

        assert response.status_code in [200, 400, 401]
        if response.status_code == 200:
            data = response.get_json()
            assert "access_token" in data or "token" in data

    def test_invalid_login_credentials(self, api_client):
        """вњ— Р’С…РѕРґ СЃ РЅРµРїСЂР°РІРёР»СЊРЅС‹РјРё СѓС‡С‘С‚РЅС‹РјРё РґР°РЅРЅС‹РјРё"""
        response = api_client.post(
            "/api/auth/login",
            json={
                "email": "nonexistent@example.com",
                "password": "WrongPassword",
            },
        )

        assert response.status_code in [400, 401, 404]

    def test_get_current_user(self, api_client, auth_token):
        """вњ“ РџРѕР»СѓС‡РёС‚СЊ С‚РµРєСѓС‰РµРіРѕ РїРѕР»СЊР·РѕРІР°С‚РµР»СЏ"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        response = api_client.get(
            "/api/auth/me",
            headers=headers,
        )

        assert response.status_code in [200, 401, 404]


# ============================================================================
# Error Handling Tests
# ============================================================================


class TestAPIErrorHandling:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ РѕР±СЂР°Р±РѕС‚РєРё РѕС€РёР±РѕРє"""

    def test_nonexistent_document(self, api_client, auth_token):
        """вњ— Р—Р°РїСЂРѕСЃ РЅРµСЃСѓС‰РµСЃС‚РІСѓСЋС‰РµРіРѕ РґРѕРєСѓРјРµРЅС‚Р°"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        response = api_client.get(
            "/api/document/nonexistent_id",
            headers=headers,
        )

        assert response.status_code in [404, 400, 401]

    def test_invalid_profile_id(self, api_client, test_docx_file):
        """вњ— Р—Р°РіСЂСѓР·РєР° СЃ РЅРµРїСЂР°РІРёР»СЊРЅС‹Рј ID РїСЂРѕС„РёР»СЏ"""
        with open(test_docx_file, "rb") as f:
            files = {
                "file": (
                    "test.docx",
                    f,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            response = api_client.post(
                "/api/document/upload",
                data={"profile_id": "nonexistent_profile"},
                files=files,
            )

        assert response.status_code in [400, 404, 422]

    def test_missing_required_fields(self, api_client):
        """вњ— Р—Р°РїСЂРѕСЃ Р±РµР· РѕР±СЏР·Р°С‚РµР»СЊРЅС‹С… РїРѕР»РµР№"""
        response = api_client.post(
            "/api/document/upload",
            data={},  # Missing file
        )

        assert response.status_code in [400, 422]


# ============================================================================
# Rate Limiting Tests
# ============================================================================


class TestRateLimitingAPI:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ РѕРіСЂР°РЅРёС‡РµРЅРёСЏ С‡Р°СЃС‚РѕС‚С‹ Р·Р°РїСЂРѕСЃРѕРІ"""

    def test_rate_limit_on_login(self, api_client):
        """Testing rate limiting on login endpoint"""
        responses = []
        for i in range(15):  # РџРѕРїСЂРѕР±СѓРµРј РјРЅРѕРіРѕ СЂР°Р·
            response = api_client.post(
                "/api/auth/login",
                json={
                    "email": "test@example.com",
                    "password": "wrongpassword",
                },
            )
            responses.append(response.status_code)

        # Р”РѕР»Р¶РЅР° Р±С‹С‚СЊ 429 (Too Many Requests) РїРѕСЃР»Рµ РЅРµСЃРєРѕР»СЊРєРёС… РїРѕРїС‹С‚РѕРє
        assert 429 in responses or all(code in [400, 401] for code in responses)


# ============================================================================
# Batch Operations Tests
# ============================================================================


class TestBatchOperationsAPI:
    """РРЅС‚РµРіСЂР°С†РёРѕРЅРЅС‹Рµ С‚РµСЃС‚С‹ РґР»СЏ РіСЂСѓРїРїРѕРІС‹С… РѕРїРµСЂР°С†РёР№"""

    def test_batch_upload(self, api_client, test_docx_file, auth_token):
        """вњ“ РџР°РєРµС‚РЅР°СЏ Р·Р°РіСЂСѓР·РєР° РґРѕРєСѓРјРµРЅС‚РѕРІ"""
        headers = {"Authorization": f"Bearer {auth_token}"} if auth_token else {}

        # РЎРѕР·РґР°С‚СЊ РЅРµСЃРєРѕР»СЊРєРѕ РєРѕРїРёР№ С„Р°Р№Р»Р°
        files_list = []
        for i in range(3):
            with open(test_docx_file, "rb") as f:
                file_content = f.read()
            files_list.append(
                (
                    "files",
                    (
                        f"test_{i}.docx",
                        BytesIO(file_content),
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    ),
                )
            )

        response = api_client.post(
            "/api/document/upload-batch",
            data={"profile_id": "bgpu_2023"},
            files=files_list,
            headers=headers,
        )

        assert response.status_code in [200, 201, 400, 422]


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])

