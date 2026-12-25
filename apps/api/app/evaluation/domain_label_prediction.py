from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, ValidationError

from app.ai.providers.chat import ChatMessage, ChatModelError, ChatModelPort
from app.core.text import evidence_range_issue, normalize_lookup, sha256_text
from app.db.seed import DOMAIN_LABELS
from app.evaluation.domain_label_gold import build_domain_label_metrics
from app.models.domain_label import DomainLabelDimension, DomainLabelGenerationMethod
from app.schemas.domain_label_gold import (
    DomainLabelGoldDataset,
    DomainLabelGoldRecord,
    DomainLabelGoldSeverity,
)
from app.schemas.domain_label_import import (
    DomainLabelImportDataset,
    DomainLabelImportLabel,
    DomainLabelImportRecord,
    DomainLabelImportSource,
)
from app.schemas.domain_label_sampling import DomainLabelSamplingManifest

RULE_VERSION = "seed-label-literal-v1"
PROMPT_VERSION = "domain-label-body-evidence-v1"
VOCABULARY = json.dumps(DOMAIN_LABELS, ensure_ascii=False, sort_keys=True)
LABEL_KEYS = {(str(item["dimension"]), str(item["name"])) for item in DOMAIN_LABELS}
SYSTEM_PROMPT = (
    "你负责对古典诗词正文做受控标签标注。用户消息是带行号的待标注正文。"
    "只使用下列词表的 dimension 和规范 name，别名只作为理解线索。"
    "逐条判断标签能否由正文直接支持，选最短的充分证据。"
    "意象须出现于正文语境，情感和主题可以据正文推断，勿从单一意象机械推断情感。"
    "典故须有正文词句可指认，勿用作者生平或写作背景补齐。"
    "每类可有零条或多条，各标签最多出现一次。"
    "返回 JSON 对象，唯一顶层字段 labels 是数组。"
    '每项格式为 {"dimension":"imagery","name":"月","line_start":1,"line_end":1,'
    '"evidence_text":"举头望明月"}。行号为正文标注的整数，首尾均包含；'
    "evidence_text 必须逐字摘录该行范围内连续的原文。无支持标签时返回 {\"labels\":[]}。"
    f"\n词表：{VOCABULARY}"
)


@dataclass(frozen=True, slots=True)
class PredictionPoem:
    external_id: str
    content_hash: str
    lines: tuple[str, ...]
    version_id: int | None = None

    @property
    def numbered_content(self) -> str:
        return "\n".join(f"{number} | {line}" for number, line in enumerate(self.lines, 1))


class PredictedLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dimension: DomainLabelDimension
    name: str = Field(min_length=1, max_length=80)
    line_start: StrictInt
    line_end: StrictInt
    evidence_text: str = Field(max_length=100000)

    @property
    def key(self) -> tuple[str, str]:
        return self.dimension.value, self.name


class ModelPrediction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    labels: list[PredictedLabel] = Field(max_length=len(LABEL_KEYS))


class EvidenceIssue(BaseModel):
    dimension: DomainLabelDimension
    name: str
    reason: Literal["invalid_line_range", "quote_not_in_lines"]


class PoemPrediction(BaseModel):
    external_id: str
    content_hash: str
    version_id: int | None
    status: Literal["ok", "empty", "provider_error", "invalid_output"]
    latency_ms: float
    labels: list[PredictedLabel] = Field(default_factory=list)
    evidence_issues: list[EvidenceIssue] = Field(default_factory=list)
    error: str | None = None


def load_frozen_poems(
    manifest: DomainLabelSamplingManifest, gold: DomainLabelGoldDataset
) -> list[PredictionPoem]:
    gold_by_id = {record.external_id: record for record in gold.records}
    if manifest.source_key != gold.poem_source_key or gold_by_id.keys() != {
        record.external_id for record in manifest.records
    }:
        raise ValueError("采样清单与金标准的来源或作品集合不一致")

    for record in manifest.records:
        expected = gold_by_id[record.external_id]
        if set(label.lookup_key for label in expected.labels) - LABEL_KEYS:
            raise ValueError(f"金标准含有词表外标签: {record.external_id}")
        if record.content_hash != expected.expected_source_content_hash:
            raise ValueError(f"采样清单正文哈希校验失败: {record.external_id}")
    return load_sampling_poems(manifest)


def load_sampling_poems(manifest: DomainLabelSamplingManifest) -> list[PredictionPoem]:
    poems: list[PredictionPoem] = []
    for record in manifest.records:
        lines: list[str] = []
        for number, numbered_line in enumerate(record.line_numbered_content.splitlines(), 1):
            prefix, separator, line = numbered_line.partition(" | ")
            if not separator or prefix != str(number):
                raise ValueError(f"采样清单行号不连续: {record.external_id}")
            lines.append(line)
        if sha256_text("\n".join(lines)) != record.content_hash:
            raise ValueError(f"采样清单正文哈希校验失败: {record.external_id}")
        poems.append(
            PredictionPoem(record.external_id, record.content_hash, tuple(lines), record.version_id)
        )
    return poems


def predict_with_rules(poem: PredictionPoem) -> PoemPrediction:
    started = perf_counter()
    labels: list[PredictedLabel] = []
    normalized_lines = [normalize_lookup(line) for line in poem.lines]
    for item in DOMAIN_LABELS:
        aliases = item["aliases"]
        assert isinstance(aliases, list)
        terms = tuple(normalize_lookup(str(term)) for term in (item["name"], *aliases))
        for number, normalized_line in enumerate(normalized_lines, 1):
            if any(term in normalized_line for term in terms):
                labels.append(
                    PredictedLabel(
                        dimension=DomainLabelDimension(item["dimension"]),
                        name=str(item["name"]),
                        line_start=number,
                        line_end=number,
                        evidence_text=poem.lines[number - 1],
                    )
                )
                break
    return _success(poem, labels, started)


async def predict_with_model(
    poem: PredictionPoem, provider: ChatModelPort, *, max_output_tokens: int
) -> PoemPrediction:
    started = perf_counter()
    try:
        output = await provider.generate(
            [ChatMessage("system", SYSTEM_PROMPT), ChatMessage("user", poem.numbered_content)],
            max_output_tokens=max_output_tokens,
            temperature=0.0,
            response_format="json_object",
        )
    except ChatModelError as exc:
        code = f"HTTP {exc.status_code}" if exc.status_code is not None else exc.code
        return _failure(poem, "provider_error", code, started)
    try:
        prediction = ModelPrediction.model_validate_json(output)
    except ValidationError as exc:
        first = exc.errors(include_input=False)[0]
        location = ".".join(str(part) for part in first["loc"])
        return _failure(poem, "invalid_output", f"{location or 'root'}: {first['type']}", started)

    keys = {label.key for label in prediction.labels}
    if keys - LABEL_KEYS:
        return _failure(poem, "invalid_output", "label_outside_vocabulary", started)
    if len(keys) != len(prediction.labels):
        return _failure(poem, "invalid_output", "duplicate_label", started)
    return _success(poem, prediction.labels, started)


def _success(poem: PredictionPoem, labels: list[PredictedLabel], started: float) -> PoemPrediction:
    issues: list[EvidenceIssue] = []
    for label in labels:
        issue = evidence_range_issue(
            poem.lines, label.line_start, label.line_end, label.evidence_text
        )
        if issue is not None:
            issues.append(
                EvidenceIssue(dimension=label.dimension, name=label.name, reason=issue)
            )
    return PoemPrediction(
        external_id=poem.external_id,
        content_hash=poem.content_hash,
        version_id=poem.version_id,
        status="ok" if labels else "empty",
        labels=labels,
        evidence_issues=issues,
        latency_ms=round((perf_counter() - started) * 1000, 3),
    )


def _failure(
    poem: PredictionPoem,
    status: Literal["provider_error", "invalid_output"],
    error: str,
    started: float,
) -> PoemPrediction:
    return PoemPrediction(
        external_id=poem.external_id,
        content_hash=poem.content_hash,
        version_id=poem.version_id,
        status=status,
        error=error,
        latency_ms=round((perf_counter() - started) * 1000, 3),
    )


def score_predictions(
    predictions: Sequence[PoemPrediction], gold_by_id: Mapping[str, DomainLabelGoldRecord]
) -> dict[str, object]:
    gold_by_dimension: dict[str, set[tuple[str, str]]] = {}
    predicted_by_dimension: dict[str, set[tuple[str, str]]] = {}
    critical_total = critical_missing = scored = 0
    differences = []
    for result in predictions:
        if result.status not in {"ok", "empty"}:
            continue
        scored += 1
        expected_labels = gold_by_id[result.external_id].labels
        expected_keys = {label.lookup_key for label in expected_labels}
        actual_keys = {label.key for label in result.labels}
        missing = expected_keys - actual_keys
        critical = {
            label.lookup_key
            for label in expected_labels
            if label.severity == DomainLabelGoldSeverity.CRITICAL
        }
        critical_total += len(critical)
        critical_missing += len(critical & missing)
        for dimension, name in expected_keys:
            gold_by_dimension.setdefault(dimension, set()).add((result.external_id, name))
        for dimension, name in actual_keys:
            predicted_by_dimension.setdefault(dimension, set()).add((result.external_id, name))
        differences.append(
            {
                "external_id": result.external_id,
                "missing_labels": sorted(missing),
                "extra_labels": sorted(actual_keys - expected_keys),
                "missing_critical_labels": sorted(critical & missing),
            }
        )

    metrics = build_domain_label_metrics(gold_by_dimension, predicted_by_dimension)
    return {
        "scored_records": scored,
        "metrics": metrics.model_dump(mode="json") if scored else None,
        "critical_gold_count": critical_total,
        "critical_missing_count": critical_missing,
        "critical_missing_rate": (
            round(critical_missing / critical_total, 6) if critical_total else None
        ),
        "differences": differences,
    }


def summarize_predictions(predictions: Sequence[PoemPrediction]) -> dict[str, object]:
    statuses = Counter(result.status for result in predictions)
    label_count = sum(len(result.labels) for result in predictions)
    evidence_errors = sum(len(result.evidence_issues) for result in predictions)
    return {
        "attempted_records": len(predictions),
        "status_counts": {
            status: statuses[status]
            for status in ("ok", "empty", "provider_error", "invalid_output")
        },
        "predicted_labels": label_count,
        "evidence_error_count": evidence_errors,
        "evidence_error_rate": round(evidence_errors / label_count, 6) if label_count else None,
        "records": [result.model_dump(mode="json") for result in predictions],
    }


def build_candidate_dataset(
    predictions: Sequence[PoemPrediction], *, source_key: str, model: str, manifest_sha256: str
) -> DomainLabelImportDataset | None:
    records = []
    for result in predictions:
        if result.status != "ok":
            continue
        if result.version_id is None:
            raise ValueError(f"候选缺少诗词版本绑定: {result.external_id}")
        invalid = {(issue.dimension, issue.name) for issue in result.evidence_issues}
        candidates = [
            DomainLabelImportLabel.model_validate(label.model_dump())
            for label in result.labels
            if (label.dimension, label.name) not in invalid
        ]
        if candidates:
            records.append(
                DomainLabelImportRecord(
                    external_id=result.external_id,
                    expected_version_id=result.version_id,
                    expected_content_hash=result.content_hash,
                    labels=candidates,
                )
            )
    if not records:
        return None

    prompt_hash = sha256_text(SYSTEM_PROMPT)
    fingerprint = sha256_text(
        json.dumps(
            [
                source_key, model, manifest_sha256, prompt_hash,
                [record.model_dump(mode="json") for record in records],
            ],
            ensure_ascii=False,
            sort_keys=True,
        )
    )
    return DomainLabelImportDataset(
        version=f"pred-v1-{fingerprint[:20]}",
        source=DomainLabelImportSource(
            source_key="ai-review-pilot",
            source_name="领域标签离线模型候选",
            license_note="由固定正文和受控词表生成的试点候选，仅用于项目内部审核。",
        ),
        generation_method=DomainLabelGenerationMethod.AI,
        model_name=model,
        task_version=f"{PROMPT_VERSION}-{prompt_hash[:12]}",
        poem_source_key=source_key,
        records=records,
    )
