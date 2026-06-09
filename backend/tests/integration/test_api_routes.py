"""Интеграционные тесты для API маршрутов."""
import os
import io
import pytest
import tempfile
from docx import Document


def test_api_document_upload_route_exists(client):
    """Тест существования маршрута для загрузки документа."""
    # Отправляем пустой запрос, ожидаем ошибку 400, но не 404
    response = client.post('/api/document/upload')
    assert response.status_code != 404, "Route /api/document/upload should exist"
    assert response.status_code == 400  # Нет файла


def test_document_upload_with_invalid_data(client):
    """Тест загрузки документа с неверными данными."""
    response = client.post('/api/document/upload', data={
        'wrong_key': 'wrong_value'
    })
    assert response.status_code == 400


def test_document_upload_with_valid_file(client):
    """Тест загрузки документа с корректным файлом."""
    # Создаём тестовый DOCX файл
    with tempfile.TemporaryDirectory() as tmpdir:
        test_path = os.path.join(tmpdir, 'test.docx')
        doc = Document()
        doc.add_paragraph("Тестовый документ")
        doc.save(test_path)

        with open(test_path, 'rb') as f:
            response = client.post(
                '/api/document/upload',
                data={'file': (io.BytesIO(f.read()), 'test.docx')},
                content_type='multipart/form-data'
            )

        assert response.status_code == 200
        assert 'check_results' in response.json
        assert 'temp_path' in response.json
        assert 'correction_success' in response.json
        assert 'quality_gate_passed' in response.json
        assert 'graduation_readiness' in response.json
        assert 'score' in response.json
        assert 'grade' in response.json
        assert response.json['score'] > 0

        quality_metrics = response.json.get('quality_metrics')
        if quality_metrics:
            assert 'before_total_issues' in quality_metrics
            assert 'after_total_issues' in quality_metrics
            assert 'attempts' in quality_metrics
            if response.json.get('quality_gate_passed'):
                assert (
                    quality_metrics['after_total_issues']
                    <= quality_metrics['before_total_issues']
                )


def test_document_upload_quality_gate_never_degrades(client):
    """Upload-flow не должен ухудшать качество результата относительно исходного документа."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_path = os.path.join(tmpdir, 'complex_quality_gate.docx')
        doc = Document()

        # Формируем документ с заведомыми нарушениями форматирования.
        for i in range(40):
            p = doc.add_paragraph(
                f"Раздел {i + 1}. Текст с некорректным форматированием для проверки quality gate."
            )
            for run in p.runs:
                run.font.name = 'Arial'
                run.font.size = None
        doc.save(test_path)

        with open(test_path, 'rb') as f:
            response = client.post(
                '/api/document/upload',
                data={'file': (io.BytesIO(f.read()), 'complex_quality_gate.docx')},
                content_type='multipart/form-data'
            )

        assert response.status_code == 200
        payload = response.json
        assert payload.get('correction_success') is True
        assert payload.get('quality_gate_passed') is True

        quality_metrics = payload.get('quality_metrics', {})
        assert quality_metrics.get('before_total_issues') is not None
        assert quality_metrics.get('after_total_issues') is not None
        assert quality_metrics.get('attempts')
        assert quality_metrics['after_total_issues'] <= quality_metrics['before_total_issues']
        assert 'fallback_applied' in quality_metrics

        readiness = payload.get('graduation_readiness', {})
        assert readiness.get('status') in {'ready', 'almost_ready', 'needs_revision', 'unknown'}


def test_document_upload_with_fake_docx_returns_400(client):
    """Файл с расширением .docx, но некорректным содержимым, должен отклоняться."""
    fake_docx = io.BytesIO(b"this is not a real docx archive")
    response = client.post(
        '/api/document/upload',
        data={'file': (fake_docx, 'fake.docx')},
        content_type='multipart/form-data',
    )

    assert response.status_code == 400
    assert 'error' in response.json


def test_document_analyze_returns_document_token(client):
    """Анализ документа возвращает токен сессии вместо temp_path для UI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_path = os.path.join(tmpdir, 'analyze_test.docx')
        doc = Document()
        doc.add_paragraph("Тестовый документ для анализа")
        doc.save(test_path)

        with open(test_path, 'rb') as f:
            response = client.post(
                '/api/document/analyze',
                data={'file': (io.BytesIO(f.read()), 'analyze_test.docx')},
                content_type='multipart/form-data'
            )

        assert response.status_code == 200
        assert 'check_results' in response.json
        assert 'document_token' in response.json
        assert response.json['document_token']
        assert 'temp_path' not in response.json
        assert 'score' in response.json
        assert 'grade' in response.json
        assert 'score' in response.json['check_results']


def test_document_analyze_is_stable_for_same_input(client):
    """Два прогона одного и того же документа должны давать стабильный total_issues_count."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_path = os.path.join(tmpdir, 'analyze_stability_test.docx')
        doc = Document()

        for i in range(20):
            paragraph = doc.add_paragraph(
                f"Параграф {i + 1} для проверки стабильности анализа"
            )
            for run in paragraph.runs:
                run.font.name = 'Arial'

        doc.save(test_path)

        with open(test_path, 'rb') as f:
            response_first = client.post(
                '/api/document/analyze',
                data={'file': (io.BytesIO(f.read()), 'analyze_stability_test.docx')},
                content_type='multipart/form-data'
            )

        with open(test_path, 'rb') as f:
            response_second = client.post(
                '/api/document/analyze',
                data={'file': (io.BytesIO(f.read()), 'analyze_stability_test.docx')},
                content_type='multipart/form-data'
            )

        assert response_first.status_code == 200
        assert response_second.status_code == 200

        payload_first = response_first.json
        payload_second = response_second.json

        total_first = payload_first['check_results']['total_issues_count']
        total_second = payload_second['check_results']['total_issues_count']
        assert total_first == total_second

        issues_first = payload_first['check_results'].get('issues', [])
        issues_second = payload_second['check_results'].get('issues', [])

        keys_first = [
            (
                issue.get('rule_name'),
                issue.get('type'),
                issue.get('location'),
                issue.get('description'),
            )
            for issue in issues_first
        ]
        keys_second = [
            (
                issue.get('rule_name'),
                issue.get('type'),
                issue.get('location'),
                issue.get('description'),
            )
            for issue in issues_second
        ]

        assert keys_first == keys_second


def test_document_autocorrect_requires_document_token(client):
    """Новый маршрут автокоррекции требует document_token."""
    response = client.post('/api/document/autocorrect', json={})

    assert response.status_code == 400
    assert 'error' in response.json


def test_legacy_autocorrect_route_returns_not_found_without_session(client):
    """Legacy маршрут совместимости отвечает 404 при отсутствии активной сессии."""
    response = client.post('/api/document/missing-session/autocorrect', json={})

    assert response.status_code == 404
    assert 'error' in response.json


def test_document_autocorrect_returns_corrected_check_results(client):
    """Автокоррекция возвращает check_results уже исправленного документа."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_path = os.path.join(tmpdir, 'autocorrect_check_results.docx')
        doc = Document()
        paragraph = doc.add_paragraph("Тест для повторного анализа после коррекции")
        for run in paragraph.runs:
            run.font.name = 'Arial'
        doc.save(test_path)

        with open(test_path, 'rb') as f:
            analyze_response = client.post(
                '/api/document/analyze',
                data={'file': (io.BytesIO(f.read()), 'autocorrect_check_results.docx')},
                content_type='multipart/form-data'
            )

        assert analyze_response.status_code == 200
        document_token = analyze_response.json['document_token']
        initial_total_issues = analyze_response.json['check_results']['total_issues_count']

        autocorrect_response = client.post(
            '/api/document/autocorrect',
            json={
                'document_token': document_token,
                'original_filename': 'autocorrect_check_results.docx',
            }
        )

        assert autocorrect_response.status_code == 200
        assert 'check_results' in autocorrect_response.json
        assert 'original_preview_path' in autocorrect_response.json
        assert 'temp_path' not in autocorrect_response.json
        assert 'quality_gate_passed' in autocorrect_response.json
        assert autocorrect_response.json['quality_gate_passed'] is True
        assert 'quality_metrics' in autocorrect_response.json
        quality_metrics = autocorrect_response.json['quality_metrics']
        assert quality_metrics['after_total_issues'] <= quality_metrics['before_total_issues']
        assert 'fallback_applied' in quality_metrics
        assert 'graduation_readiness' in autocorrect_response.json
        assert (
            autocorrect_response.json['check_results']['total_issues_count']
            <= initial_total_issues
        )


def test_documents_corrected_alias_does_not_crash_on_options(client):
    """Legacy alias /api/documents/<id>/corrected не должен падать на preflight."""
    response = client.options('/api/documents/sample.docx/corrected')
    assert response.status_code == 200


def test_document_autocorrect_degradation_keeps_corrected_file(client, monkeypatch):
    """При деградации quality gate API должен вернуть безопасный fallback без ухудшения метрик."""
    from app.api import document_routes

    before_check_results = {
        'total_issues_count': 10,
        'issues': [],
        'completion_percentage': 90.0,
    }
    after_check_results = {
        'total_issues_count': 15,
        'issues': [],
        'completion_percentage': 80.0,
    }

    class FakeWorkflowService:
        def __init__(self):
            self.completed_token = None

        def get_document_session(self, token):
            return {
                'file_path': 'C:/tmp/original.docx',
                'profile_id': 'bgpu_2023',
                'check_results': before_check_results,
                'original_filename': 'original.docx',
            }

        def analyze_document(self, file_path, filename, profile_id):
            return {
                'success': True,
                'check_results': after_check_results,
            }

        def complete_document_session(self, token):
            self.completed_token = token

    fake_workflow = FakeWorkflowService()

    monkeypatch.setattr(document_routes, 'workflow_service', fake_workflow)
    monkeypatch.setattr(
        document_routes,
        '_preserve_original_for_preview',
        lambda *_args, **_kwargs: 'original_preview.docx',
    )
    monkeypatch.setattr(
        document_routes,
        '_run_multipass_correction',
        lambda *_args, **_kwargs: {
            'success': True,
            'corrected_file_path': 'corrected_real.docx',
            'corrected_path': 'corrected_real.docx',
            'filename': 'corrected_real.docx',
            'full_corrected_path': 'C:/tmp/corrected_real.docx',
            'report': {
                'remaining_issues': 15,
                'total_issues_fixed': 0,
            },
        },
    )

    response = client.post(
        '/api/document/autocorrect',
        json={
            'document_token': 'test-token',
            'original_filename': 'original.docx',
        },
    )

    assert response.status_code == 200
    payload = response.json

    assert payload['quality_gate_passed'] is True
    assert payload['quality_gate_passed_raw'] is False
    assert payload['degradation_detected'] is True
    assert payload['corrected_file_path'] == 'original_preview.docx'
    assert payload['corrected_path'] == 'original_preview.docx'
    assert payload['filename'] == 'original_preview.docx'
    assert payload['original_preview_path'] == 'original_preview.docx'
    assert payload['check_results']['total_issues_count'] == 10
    assert payload['improvement']['before_total_issues'] == 10
    assert payload['improvement']['after_total_issues'] == 10
    assert payload['quality_metrics']['fallback_applied'] is True
    assert payload['quality_metrics']['after_total_issues'] == 10
    assert payload['postcheck_results']['total_issues_count'] == 15
    assert payload['postcheck_improvement']['after_total_issues'] == 15
    assert payload['postcheck_quality_metrics']['after_total_issues'] == 15
    assert 'degradation_reason' in payload
    assert payload.get('warnings')
    assert fake_workflow.completed_token == 'test-token'


def test_document_autocorrect_forces_autofixable_to_zero(client, monkeypatch):
    """При отсутствии прогресса остаток auto_fixable должен реклассифицироваться в manual."""
    from app.api import document_routes

    before_check_results = {
        'total_issues_count': 10,
        'issues': [],
        'completion_percentage': 80.0,
    }

    def _make_after_check_results():
        return {
            'total_issues_count': 6,
            'completion_percentage': 90.0,
            'issues': [
                {
                    'type': 'font_name',
                    'rule_name': 'Шрифт',
                    'severity': 'high',
                    'location': 'Параграф 1',
                    'description': 'Неверный шрифт',
                    'auto_fixable': True,
                }
            ],
            'statistics': {
                'auto_fixable_count': 1,
                'severity': {'high': 1, 'medium': 0, 'low': 0},
                'issues_by_location': {'Параграф 1': 1},
                'categories': {
                    'Шрифт': {
                        'total': 1,
                        'high': 1,
                        'medium': 0,
                        'low': 0,
                        'fixable': 1,
                    }
                },
            },
        }

    class FakeWorkflowService:
        def __init__(self):
            self.completed_token = None
            self.analyze_calls = 0

        def get_document_session(self, token):
            return {
                'file_path': 'C:/tmp/original.docx',
                'profile_id': 'bgpu_2023',
                'check_results': before_check_results,
                'original_filename': 'original.docx',
            }

        def analyze_document(self, file_path, filename, profile_id):
            self.analyze_calls += 1
            return {
                'success': True,
                'check_results': _make_after_check_results(),
            }

        def complete_document_session(self, token):
            self.completed_token = token

    class FakeCorrector:
        def __init__(self, profile_data=None):
            self.profile_data = profile_data

        def correct_document(self, file_path, errors=None, out_path=None):
            return out_path or file_path

    fake_workflow = FakeWorkflowService()

    monkeypatch.setattr(document_routes, 'workflow_service', fake_workflow)
    monkeypatch.setattr(document_routes, 'DocumentCorrector', FakeCorrector)
    monkeypatch.setattr(
        document_routes,
        '_preserve_original_for_preview',
        lambda *_args, **_kwargs: 'original_preview.docx',
    )
    monkeypatch.setattr(
        document_routes,
        '_run_multipass_correction',
        lambda *_args, **_kwargs: {
            'success': True,
            'corrected_file_path': 'corrected_real.docx',
            'corrected_path': 'corrected_real.docx',
            'filename': 'corrected_real.docx',
            'full_corrected_path': 'C:/tmp/corrected_real.docx',
            'report': {
                'remaining_issues': 6,
                'total_issues_fixed': 0,
            },
        },
    )

    response = client.post(
        '/api/document/autocorrect',
        json={
            'document_token': 'test-token',
            'original_filename': 'original.docx',
        },
    )

    assert response.status_code == 200
    payload = response.json

    assert payload['autofix_metrics']['initial_autofixable'] == 1
    assert payload['autofix_metrics']['remaining_autofixable'] == 0
    assert payload['autofix_metrics']['fixed_autofixable'] == 0
    assert payload['autofix_metrics']['stopped_reason'] == 'no_progress'
    assert payload['check_results']['statistics']['auto_fixable_count'] == 0
    assert payload['check_results']['issues'][0]['auto_fixable'] is False
    assert payload['check_results']['issues'][0]['autocorrect_exhausted'] is True
    assert payload['quality_metrics']['autofixable_after'] == 0
    assert fake_workflow.analyze_calls >= 2
    assert fake_workflow.completed_token == 'test-token'


def test_document_autocorrect_syncs_totals_with_final_reanalysis(client, monkeypatch):
    """API автокоррекции должен возвращать тот же total_issues_count, что и повторный analyze."""
    from app.api import document_routes

    before_check_results = {
        'total_issues_count': 10,
        'issues': [],
        'completion_percentage': 90.0,
    }

    with tempfile.TemporaryDirectory() as tmpdir:
        corrected_path = os.path.join(tmpdir, 'corrected_real.docx')
        doc = Document()
        doc.add_paragraph('Синхронизация post-check после автокоррекции')
        doc.save(corrected_path)

        class FakeWorkflowService:
            def __init__(self):
                self.analyze_calls = 0
                self.completed_token = None

            def get_document_session(self, token):
                return {
                    'file_path': corrected_path,
                    'profile_id': 'bgpu_2023',
                    'check_results': before_check_results,
                    'original_filename': 'original.docx',
                }

            def analyze_document(self, file_path, filename, profile_id):
                self.analyze_calls += 1
                if self.analyze_calls == 1:
                    return {
                        'success': True,
                        'check_results': {
                            'total_issues_count': 5,
                            'issues': [],
                            'statistics': {'auto_fixable_count': 0},
                            'completion_percentage': 95.0,
                        },
                    }

                return {
                    'success': True,
                    'check_results': {
                        'total_issues_count': 8,
                        'issues': [],
                        'statistics': {'auto_fixable_count': 0},
                        'completion_percentage': 92.0,
                    },
                }

            def complete_document_session(self, token):
                self.completed_token = token

        fake_workflow = FakeWorkflowService()

        monkeypatch.setattr(document_routes, 'workflow_service', fake_workflow)
        monkeypatch.setattr(
            document_routes,
            '_preserve_original_for_preview',
            lambda *_args, **_kwargs: 'original_preview.docx',
        )
        monkeypatch.setattr(
            document_routes,
            '_run_multipass_correction',
            lambda *_args, **_kwargs: {
                'success': True,
                'corrected_file_path': 'corrected_real.docx',
                'corrected_path': 'corrected_real.docx',
                'filename': 'corrected_real.docx',
                'full_corrected_path': corrected_path,
                'report': {
                    'remaining_issues': 5,
                    'total_issues_fixed': 5,
                },
            },
        )
        monkeypatch.setattr(
            document_routes,
            '_force_autofixable_issues_to_zero',
            lambda _full_path, _filename, _profile_id, check_results, _max_iterations=3: (
                check_results,
                {
                    'initial_autofixable': 0,
                    'remaining_autofixable': 0,
                    'iterations': 0,
                    'reclassified_autofixable': 0,
                    'stopped_reason': 'resolved',
                },
            ),
        )
        monkeypatch.setattr(document_routes, '_register_exhausted_autofix_issues', lambda *_args: None)
        monkeypatch.setattr(document_routes, '_apply_autofix_registry_overrides', lambda *_args: 0)

        response = client.post(
            '/api/document/autocorrect',
            json={
                'document_token': 'test-token',
                'original_filename': 'original.docx',
            },
        )

        assert response.status_code == 200
        payload = response.json

        assert fake_workflow.analyze_calls == 2
        assert payload['check_results']['total_issues_count'] == 8
        assert payload['improvement']['before_total_issues'] == 10
        assert payload['improvement']['after_total_issues'] == 8
        assert payload['quality_metrics']['after_total_issues'] == 8
        assert payload.get('warnings')
        assert any(
            'синхронизированы с повторным анализом' in warning.lower()
            for warning in payload.get('warnings', [])
        )
        assert fake_workflow.completed_token == 'test-token'


def test_reupload_corrected_document_returns_factual_autofixable_count(client):
    """Повторная загрузка исправленного файла должна возвращать фактический auto-fixable count."""
    from app.api import document_routes

    with tempfile.TemporaryDirectory() as tmpdir:
        source_path = os.path.join(tmpdir, 'source.docx')
        doc = Document()
        for i in range(20):
            paragraph = doc.add_paragraph(
                f"Тестовый абзац {i + 1}. Проверка повторной загрузки исправленного файла."
            )
            for run in paragraph.runs:
                run.font.name = 'Arial'
                run.font.size = None
        doc.save(source_path)

        with open(source_path, 'rb') as source_file:
            analyze_before = client.post(
                '/api/document/analyze',
                data={'file': (io.BytesIO(source_file.read()), 'source.docx')},
                content_type='multipart/form-data',
            )

        assert analyze_before.status_code == 200
        before_payload = analyze_before.json
        document_token = before_payload.get('document_token')
        assert document_token

        autocorrect_response = client.post(
            '/api/document/autocorrect',
            json={
                'document_token': document_token,
                'original_filename': 'source.docx',
            },
        )

        assert autocorrect_response.status_code == 200
        autocorrect_payload = autocorrect_response.json
        corrected_file_name = (
            autocorrect_payload.get('corrected_file_path')
            or autocorrect_payload.get('filename')
        )
        assert corrected_file_name

        corrected_abs_path = os.path.join(document_routes.CORRECTIONS_DIR, corrected_file_name)
        assert os.path.exists(corrected_abs_path)

        with open(corrected_abs_path, 'rb') as corrected_file:
            analyze_after_reupload = client.post(
                '/api/document/analyze',
                data={
                    'file': (io.BytesIO(corrected_file.read()), 'source_corrected.docx')
                },
                content_type='multipart/form-data',
            )

        assert analyze_after_reupload.status_code == 200
        reupload_payload = analyze_after_reupload.json
        statistics = reupload_payload.get('check_results', {}).get('statistics', {})
        issues = reupload_payload.get('check_results', {}).get('issues', [])
        factual_count = sum(
            1
            for issue in issues
            if isinstance(issue, dict)
            and (issue.get('auto_fixable') or issue.get('can_autocorrect'))
        )
        assert statistics.get('auto_fixable_count') == factual_count


def test_autofix_registry_uses_docx_fingerprint_when_hash_changes(monkeypatch, tmp_path):
    """Override-метки автоисправления должны применяться при новом хэше, если DOCX-содержимое то же."""
    from app.api import document_routes

    registry_path = tmp_path / 'autofix_registry.json'
    monkeypatch.setattr(document_routes, 'AUTOFIX_REGISTRY_PATH', str(registry_path))

    file_a = tmp_path / 'corrected_a.docx'
    file_b = tmp_path / 'corrected_b.docx'
    file_a.write_bytes(b'a')
    file_b.write_bytes(b'b')

    def _fake_sha256(path):
        return 'hash-a' if os.path.basename(path) == 'corrected_a.docx' else 'hash-b'

    monkeypatch.setattr(document_routes, '_calculate_file_sha256', _fake_sha256)
    monkeypatch.setattr(document_routes, '_calculate_docx_content_fingerprint', lambda _path: 'docx-fp-1')

    exhausted_check_results = {
        'issues': [
            {
                'type': 'font_name',
                'rule_name': 'Шрифт',
                'location': 'Параграф 1',
                'description': 'Неверный шрифт',
                'auto_fixable': False,
                'can_autocorrect': False,
                'autocorrect_exhausted': True,
            }
        ],
        'statistics': {
            'auto_fixable_count': 0,
            'categories': {
                'Шрифт': {
                    'total': 1,
                    'high': 1,
                    'medium': 0,
                    'low': 0,
                    'fixable': 0,
                }
            },
        },
    }

    document_routes._register_exhausted_autofix_issues(str(file_a), exhausted_check_results)

    reupload_check_results = {
        'issues': [
            {
                'type': 'font_name',
                'rule_name': 'Шрифт',
                'location': 'Параграф 1',
                'description': 'Неверный шрифт',
                'auto_fixable': True,
                'can_autocorrect': True,
            }
        ],
        'statistics': {
            'auto_fixable_count': 1,
            'categories': {
                'Шрифт': {
                    'total': 1,
                    'high': 1,
                    'medium': 0,
                    'low': 0,
                    'fixable': 1,
                }
            },
        },
    }

    reclassified = document_routes._apply_autofix_registry_overrides(
        str(file_b),
        reupload_check_results,
    )

    assert reclassified == 1
    issue = reupload_check_results['issues'][0]
    assert issue['auto_fixable'] is False
    assert issue['can_autocorrect'] is False
    assert issue['autocorrect_exhausted'] is True
    assert reupload_check_results['statistics']['auto_fixable_count'] == 0
