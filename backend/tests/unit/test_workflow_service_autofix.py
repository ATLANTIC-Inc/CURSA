"""Тесты нормализации auto_fixable в workflow_service."""

from app.services.workflow_service import _stabilize_check_results


def test_stabilize_check_results_drops_unsupported_autofix_flags():
    check_results = {
        "issues": [
            {
                "type": "ordinal_no_suffix",
                "rule_name": "Порядковые числительные",
                "severity": "medium",
                "location": "Параграф 1",
                "description": "Нет падежного окончания",
                "auto_fixable": True,
            },
            {
                "type": "font_name",
                "rule_name": "Шрифт",
                "severity": "high",
                "location": "Параграф 2",
                "description": "Неверный шрифт",
                "auto_fixable": True,
            },
        ],
        "statistics": {
            "severity": {"high": 0, "medium": 0, "low": 0},
            "auto_fixable_count": 0,
            "issues_by_location": {},
            "categories": {},
        },
    }

    normalized = _stabilize_check_results(check_results)

    assert normalized["total_issues_count"] == 2
    assert normalized["statistics"]["auto_fixable_count"] == 1

    by_type = {issue["type"]: issue for issue in normalized["issues"]}
    assert by_type["ordinal_no_suffix"]["auto_fixable"] is False
    assert by_type["ordinal_no_suffix"]["autocorrect_unsupported"] is True
    assert by_type["font_name"]["auto_fixable"] is True


def test_stabilize_check_results_counts_only_supported_autofix_per_category():
    check_results = {
        "issues": [
            {
                "type": "font_name",
                "rule_name": "Шрифт",
                "severity": "high",
                "location": "Параграф 1",
                "description": "Неверный шрифт",
                "auto_fixable": True,
            },
            {
                "type": "font_size",
                "rule_name": "Шрифт",
                "severity": "medium",
                "location": "Параграф 2",
                "description": "Неверный размер",
                "auto_fixable": True,
            },
            {
                "type": "ordinal_no_suffix",
                "rule_name": "Числительные",
                "severity": "low",
                "location": "Параграф 3",
                "description": "Нет окончания",
                "auto_fixable": True,
            },
        ],
        "statistics": {
            "severity": {"high": 0, "medium": 0, "low": 0},
            "auto_fixable_count": 0,
            "issues_by_location": {},
            "categories": {},
        },
    }

    normalized = _stabilize_check_results(check_results)

    categories = normalized["statistics"]["categories"]
    assert categories["Шрифт"]["fixable"] == 2
    assert categories["Числительные"]["fixable"] == 0
    assert normalized["statistics"]["auto_fixable_count"] == 2
