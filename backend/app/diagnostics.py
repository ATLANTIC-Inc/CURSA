"""Централизованные инструменты диагностики запросов и ошибок."""

from __future__ import annotations

import json
import re
import time
import uuid
from typing import Any, Dict

from flask import Flask, g, jsonify, request
from werkzeug.exceptions import HTTPException


REQUEST_ID_HEADER = "X-Request-ID"
REQUEST_TIME_HEADER = "X-Process-Time-Ms"
_SUSPICIOUS_MOJIBAKE_FRAGMENT = re.compile(r"Р[Ѐ-ӿ]|Р\S|Ð.|Ñ.|вЂ|в„|�")
_CYRILLIC_CHAR = re.compile(r"[Ѐ-ӿ]")
_MOJIBAKE_MARKERS = ("РЎ", "РЋ", "РІ", "Ð", "Ñ", "Â", "Ã", "вЂ", "в„", "�")


def _looks_mojibake(value: str) -> bool:
    return bool(_SUSPICIOUS_MOJIBAKE_FRAGMENT.search(value))


def _mojibake_marker_count(value: str) -> int:
    return sum(value.count(marker) for marker in _MOJIBAKE_MARKERS)


def repair_mojibake_text(value: str) -> str:
    """Пытается восстановить строку, поврежденную из-за неправильной декодировки UTF-8."""
    if not value or not _looks_mojibake(value):
        return value

    candidates = {value}
    frontier = [value]

    for _ in range(3):
        next_frontier = []
        for candidate in frontier:
            for source_encoding in ("cp1251", "latin-1"):
                try:
                    restored = candidate.encode(source_encoding).decode("utf-8")
                except UnicodeError:
                    continue

                if restored not in candidates:
                    candidates.add(restored)
                    next_frontier.append(restored)

        if not next_frontier:
            break
        frontier = next_frontier

    best = min(
        candidates,
        key=lambda item: (
            _mojibake_marker_count(item),
            -len(_CYRILLIC_CHAR.findall(item)),
            len(item),
        ),
    )
    return best if _mojibake_marker_count(best) < _mojibake_marker_count(value) else value


def normalize_mojibake_payload(value: Any) -> Any:
    """Рекурсивно нормализует поврежденные строки в JSON-подобной структуре."""
    if isinstance(value, str):
        return repair_mojibake_text(value)
    if isinstance(value, list):
        return [normalize_mojibake_payload(item) for item in value]
    if isinstance(value, dict):
        return {key: normalize_mojibake_payload(item) for key, item in value.items()}
    return value


def _is_api_request() -> bool:
    path = request.path or ""
    return path.startswith("/api/")


def _request_summary() -> Dict[str, Any]:
    return {
        "request_id": getattr(g, "request_id", None),
        "method": request.method,
        "path": request.path,
        "query": request.query_string.decode("utf-8", errors="ignore"),
        "remote_addr": request.headers.get("X-Forwarded-For", request.remote_addr),
        "user_agent": request.user_agent.string,
        "endpoint": request.endpoint,
    }


def install_request_diagnostics(app: Flask) -> None:
    """Устанавливает request-id и тайминг для каждого запроса."""

    @app.before_request
    def _before_request() -> None:
        incoming = (request.headers.get(REQUEST_ID_HEADER) or "").strip()
        g.request_id = incoming or str(uuid.uuid4())
        g.request_started_at = time.perf_counter()

    @app.after_request
    def _after_request(response):
        if _is_api_request() and response.mimetype == "application/json":
            raw_payload = response.get_data(as_text=True)
            if raw_payload:
                try:
                    parsed_payload = json.loads(raw_payload)
                    normalized_payload = normalize_mojibake_payload(parsed_payload)
                    if normalized_payload != parsed_payload:
                        response.set_data(
                            json.dumps(normalized_payload, ensure_ascii=False)
                        )
                except (TypeError, ValueError):
                    # Не ломаем ответ, если payload неожиданного формата.
                    pass

        request_id = getattr(g, "request_id", None)
        started_at = getattr(g, "request_started_at", None)

        if request_id:
            response.headers[REQUEST_ID_HEADER] = request_id

        if isinstance(started_at, float):
            duration_ms = (time.perf_counter() - started_at) * 1000
            response.headers[REQUEST_TIME_HEADER] = f"{duration_ms:.2f}"

            # INFO для серверных проблем и DEBUG для остального.
            if response.status_code >= 500:
                app.logger.error(
                    "Request finished with server error",
                    extra={
                        **_request_summary(),
                        "status_code": response.status_code,
                        "duration_ms": round(duration_ms, 2),
                    },
                )
            else:
                app.logger.debug(
                    "Request finished",
                    extra={
                        **_request_summary(),
                        "status_code": response.status_code,
                        "duration_ms": round(duration_ms, 2),
                    },
                )

        return response


def install_error_diagnostics(app: Flask) -> None:
    """Регистрирует унифицированный JSON-обработчик ошибок для API."""

    @app.errorhandler(Exception)
    def _handle_unexpected_error(error: Exception):
        request_meta = _request_summary()

        if isinstance(error, HTTPException):
            status_code = int(error.code or 500)
            error_message = error.description or "HTTP error"

            # Не переписываем non-API страницы HTML-ответами.
            if not _is_api_request():
                return error

            # 5xx — с traceback, 4xx — как warning.
            if status_code >= 500:
                app.logger.exception(
                    "HTTP exception during API request",
                    extra={**request_meta, "status_code": status_code},
                )
            else:
                app.logger.warning(
                    "HTTP client error during API request",
                    extra={**request_meta, "status_code": status_code},
                )

            payload = {
                "error": error_message,
                "status": status_code,
                "request_id": request_meta.get("request_id"),
            }
            return jsonify(payload), status_code

        app.logger.exception(
            "Unhandled exception during request",
            extra=request_meta,
        )

        if _is_api_request():
            payload = {
                "error": "Внутренняя ошибка сервера",
                "status": 500,
                "request_id": request_meta.get("request_id"),
            }
            return jsonify(payload), 500

        return error
