from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from app.ai.providers.chat import ChatModelError, ChatModelPort
from app.core.text import sha256_text
from app.evaluation.domain_label_prediction import (
    PredictionPoem,
    build_candidate_dataset,
    load_frozen_poems,
    predict_with_model,
    predict_with_rules,
    score_predictions,
    summarize_predictions,
)
from app.schemas.domain_label_gold import DomainLabelGoldDataset, DomainLabelGoldRecord
from app.schemas.domain_label_sampling import DomainLabelSamplingManifest

EVAL_ROOT = Path(__file__).resolve().parents[3] / "data" / "eval"
MOON_PREDICTION = {
    "dimension": "imagery",
    "name": "月",
    "line_start": 1,
    "line_end": 1,
    "evidence_text": "海上生明月",
}


def _poem(external_id: str) -> PredictionPoem:
    content = "海上生明月，天涯共此时。\n举杯邀故人。"
    return PredictionPoem(external_id, sha256_text(content), tuple(content.splitlines()), 7)


@pytest.mark.parametrize(
    ("response", "status", "reason"),
    [
        ('{"labels":[]}', "empty", None),
        ("{}", "invalid_output", "labels: missing"),
        (
            json.dumps({"labels": [{**MOON_PREDICTION, "line_start": "1"}]}),
            "invalid_output",
            "labels.0.line_start: int_type",
        ),
        (
            json.dumps({"labels": [{**MOON_PREDICTION, "name": "明月"}]}),
            "invalid_output",
            "label_outside_vocabulary",
        ),
        (
            json.dumps({"labels": [MOON_PREDICTION, MOON_PREDICTION]}),
            "invalid_output",
            "duplicate_label",
        ),
        (ChatModelError("upstream body", status_code=429), "provider_error", "HTTP 429"),
    ],
)
async def test_model_reports_empty_and_failures_separately(
    response: str | ChatModelError, status: str, reason: str | None
) -> None:
    provider = AsyncMock(spec=ChatModelPort)
    if isinstance(response, ChatModelError):
        provider.generate.side_effect = response
    else:
        provider.generate.return_value = response

    poem = _poem("poem-a")
    result = await predict_with_model(poem, provider, max_output_tokens=1200)

    assert result.status == status
    assert result.error == reason
    assert not result.labels
    messages = provider.generate.call_args.args[0]
    assert [message.role for message in messages] == ["system", "user"]
    assert messages[1].content == poem.numbered_content
    assert provider.generate.call_args.kwargs["response_format"] == "json_object"


async def test_evidence_errors_are_reported_independently_of_classification() -> None:
    poem = _poem("poem-a")
    provider = AsyncMock(spec=ChatModelPort)
    provider.generate.return_value = json.dumps(
        {"labels": [{**MOON_PREDICTION, "line_start": 2, "line_end": 2}]}
    )
    prediction = await predict_with_model(poem, provider, max_output_tokens=1200)
    provider.generate.side_effect = ChatModelError("timeout")
    failed = await predict_with_model(_poem("poem-b"), provider, max_output_tokens=1200)
    gold = DomainLabelGoldRecord.model_validate(
        {
            "external_id": poem.external_id,
            "title": "测试诗",
            "author": "测试作者",
            "expected_source_content_hash": poem.content_hash,
            "labels": [
                {
                    "dimension": "imagery",
                    "name": "月",
                    "severity": "critical",
                    "evidence": [
                        {"evidence_text": "海上生明月", "line_start": 1, "line_end": 1}
                    ],
                }
            ],
        }
    )
    report = score_predictions([prediction, failed], {poem.external_id: gold})

    assert prediction.status == "ok"
    assert prediction.evidence_issues[0].reason == "quote_not_in_lines"
    assert summarize_predictions([prediction, failed])["evidence_error_rate"] == 1.0
    assert report["scored_records"] == 1
    assert report["critical_missing_count"] == 0
    assert isinstance(report["metrics"], dict)
    assert report["metrics"]["micro"]["f1"] == 1.0


async def test_candidate_export_preserves_version_and_skips_bad_evidence() -> None:
    poem = _poem("poem-a")
    provider = AsyncMock(spec=ChatModelPort)
    provider.generate.return_value = json.dumps(
        {
            "labels": [
                MOON_PREDICTION,
                {
                    "dimension": "theme",
                    "name": "羁旅",
                    "line_start": 2,
                    "line_end": 2,
                    "evidence_text": "天涯",
                },
            ]
        }
    )
    prediction = await predict_with_model(poem, provider, max_output_tokens=1200)
    batch = build_candidate_dataset(
        [prediction], source_key="source", model="deepseek-flash", manifest_sha256="a" * 64
    )
    assert batch is not None
    assert batch.generation_method == "ai"
    assert batch.records[0].expected_version_id == poem.version_id
    assert batch.records[0].expected_content_hash == poem.content_hash
    assert [label.name for label in batch.records[0].labels] == ["月"]
    assert build_candidate_dataset(
        [prediction], source_key="source", model="deepseek-flash", manifest_sha256="a" * 64
    ) == batch


def test_rules_return_matching_line_and_frozen_loader_checks_content_hash() -> None:
    rules = predict_with_rules(_poem("poem-a"))
    assert any(
        label.name == "月"
        and label.line_start == 1
        and label.evidence_text == "海上生明月，天涯共此时。"
        for label in rules.labels
    )
    manifest = DomainLabelSamplingManifest.model_validate_json(
        (EVAL_ROOT / "domain_label_gold_v2_sampling.json").read_bytes()
    )
    gold = DomainLabelGoldDataset.model_validate_json(
        (EVAL_ROOT / "domain_label_gold_v2.json").read_bytes()
    )
    assert len(load_frozen_poems(manifest, gold)) == 24
    manifest.records[0].line_numbered_content += "多写一字"
    with pytest.raises(ValueError, match="正文哈希"):
        load_frozen_poems(manifest, gold)
