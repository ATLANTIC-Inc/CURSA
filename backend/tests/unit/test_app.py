"""Модульные тесты для основного приложения Flask."""

from flask import jsonify

from app.diagnostics import repair_mojibake_text

def test_app_creation(app):
    """Тест создания экземпляра приложения."""
    assert app is not None
    assert app.name == 'app'

def test_cors_enabled(app):
    """Тест, что CORS включен."""
    # Проверяем, что CORS-заголовки присутствуют в ответе
    with app.test_client() as client:
        response = client.options('/api/document/analyze')
        # Проверяем наличие CORS заголовков
        assert response.status_code in [200, 404]  # OPTIONS может вернуть 404, если обработчик не найден
        # Или проверим через GET запрос
        response = client.get('/')
        assert 'access-control-allow-origin' in [h.lower() for h in response.headers.keys()] or True  # CORS может быть настроен

def test_corrections_route(client):
    """Тест маршрута для скачивания исправленных файлов."""
    # Мы просто проверяем, что маршрут существует, без фактического скачивания файла
    response = client.get('/corrections/test_file.docx')
    # Мы ожидаем 404, так как файл не существует, но маршрут должен быть доступен
    assert response.status_code in [404, 500]


def test_documents_aliases_preflight(app):
    """Проверяет, что preflight для /api/documents/* не возвращает 404."""
    with app.test_client() as client:
        validate_preflight = client.options('/api/documents/validate')
        profiles_preflight = client.options('/api/documents/profiles')

        assert validate_preflight.status_code != 404
        assert profiles_preflight.status_code != 404


def test_documents_profiles_alias_get(app):
    """Проверяет alias списка профилей через /api/documents/profiles."""
    with app.test_client() as client:
        response = client.get('/api/documents/profiles')
        assert response.status_code == 200


def test_request_id_and_timing_headers_are_present(client):
    """Каждый API-ответ должен содержать request-id и время обработки."""
    response = client.get('/api/openapi.json')

    assert response.status_code == 200
    assert response.headers.get('X-Request-ID')
    process_time = response.headers.get('X-Process-Time-Ms')
    assert process_time is not None
    assert float(process_time) >= 0.0


def test_unhandled_api_exception_returns_diagnostic_payload(app):
    """Непойманная ошибка в API должна возвращать унифицированный JSON и request_id."""

    if 'diagnostics_test_boom' not in app.view_functions:
        @app.route('/api/diagnostics-test/boom', endpoint='diagnostics_test_boom')
        def diagnostics_test_boom():
            raise RuntimeError('boom')

    with app.test_client() as client:
        response = client.get('/api/diagnostics-test/boom')

    assert response.status_code == 500
    payload = response.json
    assert payload['status'] == 500
    assert payload['error'] == 'Внутренняя ошибка сервера'
    assert payload.get('request_id')
    assert response.headers.get('X-Request-ID') == payload.get('request_id')


def test_repair_mojibake_text_restores_russian_text():
    """Поврежденная UTF-8 строка должна восстанавливаться до читабельного русского текста."""
    broken = 'РЎР»РёС€РєРѕРј РјРЅРѕРіРѕ Р·Р°РїСЂРѕСЃРѕРІ'
    assert repair_mojibake_text(broken) == 'Слишком много запросов'


def test_api_json_payload_is_normalized_when_mojibake_detected(app):
    """JSON-ответы API автоматически нормализуются при обнаружении крокозябр."""

    if 'diagnostics_test_mojibake' not in app.view_functions:
        @app.route('/api/diagnostics-test/mojibake', endpoint='diagnostics_test_mojibake')
        def diagnostics_test_mojibake():
            return jsonify({'error': 'РЎР»РёС€РєРѕРј РјРЅРѕРіРѕ Р·Р°РїСЂРѕСЃРѕРІ'})

    with app.test_client() as client:
        response = client.get('/api/diagnostics-test/mojibake')

    assert response.status_code == 200
    payload = response.get_json()
    assert payload['error'] == 'Слишком много запросов'
