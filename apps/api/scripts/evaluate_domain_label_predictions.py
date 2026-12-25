from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

import httpx

APP_ROOT = Path(__file__).resolve().parents[1]
EVAL_ROOT = Path(__file__).resolve().parents[3] / "data" / "eval"
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from app.ai.providers.deepseek import DeepSeekChatProvider  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.text import sha256_text  # noqa: E402
from app.evaluation.domain_label_prediction import (  # noqa: E402
    PROMPT_VERSION,
    RULE_VERSION,
    SYSTEM_PROMPT,
    VOCABULARY,
    PoemPrediction,
    PredictionPoem,
    build_candidate_dataset,
    load_frozen_poems,
    load_sampling_poems,
    predict_with_model,
    predict_with_rules,
    score_predictions,
    summarize_predictions,
)
from app.schemas.corpus_import import CorpusImportDataset  # noqa: E402
from app.schemas.domain_label_gold import DomainLabelGoldDataset  # noqa: E402
from app.schemas.domain_label_import import DomainLabelImportDataset  # noqa: E402
from app.schemas.domain_label_sampling import DomainLabelSamplingManifest  # noqa: E402

DEFAULT_MANIFEST = EVAL_ROOT / "domain_label_gold_v2_sampling.json"
DEFAULT_GOLD = EVAL_ROOT / "domain_label_gold_v2.json"
TOKEN_FIELDS = (
    "prompt_tokens",
    "completion_tokens",
    "prompt_cache_hit_tokens",
    "prompt_cache_miss_tokens",
)


def select_smoke_poems(
    corpus: CorpusImportDataset, frozen: list[PredictionPoem], limit: int
) -> list[PredictionPoem]:
    frozen_ids = {poem.external_id for poem in frozen}
    frozen_hashes = {poem.content_hash for poem in frozen}
    chosen: list[PredictionPoem] = []
    for record in corpus.records:
        lines = tuple(record.content.splitlines())
        content_hash = sha256_text("\n".join(lines))
        if record.external_id in frozen_ids or content_hash in frozen_hashes:
            continue
        chosen.append(PredictionPoem(record.external_id, content_hash, lines))
        if len(chosen) == limit:
            break
    if not chosen:
        raise ValueError("语料文件没有可用于联调的独立作品")
    return chosen


async def run_model(
    poems: list[PredictionPoem], model: str
) -> tuple[list[PoemPrediction], dict[str, object]]:
    settings = get_settings()
    api_key = settings.deepseek_api_key
    if api_key is None or not api_key.get_secret_value().strip():
        raise ValueError("DEEPSEEK_API_KEY 未配置")

    reported_models: set[str] = set()
    usage_rows: list[dict[str, int]] = []

    async def capture_usage(response: httpx.Response) -> None:
        if not response.is_success:
            return
        await response.aread()
        try:
            data = response.json()
        except ValueError:
            return
        if not isinstance(data, dict):
            return
        reported_model = data.get("model")
        if isinstance(reported_model, str):
            reported_models.add(reported_model)
        usage = data.get("usage")
        if not isinstance(usage, dict):
            return
        usage_rows.append(
            {field: usage[field] for field in TOKEN_FIELDS if type(usage.get(field)) is int}
        )

    started = perf_counter()
    async with httpx.AsyncClient(
        timeout=settings.deepseek_timeout_seconds, event_hooks={"response": [capture_usage]}
    ) as client:
        provider = DeepSeekChatProvider(
            api_key=api_key.get_secret_value(),
            base_url=settings.deepseek_base_url,
            model=model,
            client=client,
            thinking=False,
        )
        results = [
            await predict_with_model(
                poem, provider, max_output_tokens=settings.deepseek_max_output_tokens
            )
            for poem in poems
        ]
    usage_summary = {}
    for field in TOKEN_FIELDS:
        values = [row[field] for row in usage_rows if field in row]
        usage_summary[field] = {
            "tokens": sum(values) if values else None,
            "reported_requests": len(values),
        }
    return results, {
        "requested_model": model,
        "reported_models": sorted(reported_models),
        "prompt_version": PROMPT_VERSION,
        "prompt_sha256": sha256_text(SYSTEM_PROMPT),
        "response_format": "json_object",
        "temperature": 0.0,
        "thinking": False,
        "max_output_tokens": settings.deepseek_max_output_tokens,
        "timeout_seconds": settings.deepseek_timeout_seconds,
        "wall_time_ms": round((perf_counter() - started) * 1000, 3),
        "usage": usage_summary,
    }


async def evaluate(
    args: argparse.Namespace,
) -> tuple[dict[str, object], int, DomainLabelImportDataset | None]:
    manifest_bytes = args.manifest.read_bytes()
    manifest = DomainLabelSamplingManifest.model_validate_json(manifest_bytes)
    manifest_hash = hashlib.sha256(manifest_bytes).hexdigest()
    gold_by_id = {}
    report: dict[str, object] = {
        "report_version": "domain-label-offline-prediction-v1",
        "generated_at": datetime.now(UTC).isoformat(),
        "vocabulary_sha256": sha256_text(VOCABULARY),
        "manifest_version": manifest.version,
        "manifest_sha256": manifest_hash,
    }
    if args.predict_only:
        poems = load_sampling_poems(manifest)
    else:
        gold_bytes = args.gold.read_bytes()
        gold = DomainLabelGoldDataset.model_validate_json(gold_bytes)
        poems = load_frozen_poems(manifest, gold)
        report["gold_version"] = gold.version
        report["gold_sha256"] = hashlib.sha256(gold_bytes).hexdigest()
        if args.corpus is None:
            gold_by_id = {record.external_id: record for record in gold.records}

    if args.corpus is not None:
        corpus_bytes = args.corpus.read_bytes()
        corpus = CorpusImportDataset.model_validate_json(corpus_bytes)
        poems = select_smoke_poems(corpus, poems, args.limit or 3)
        report["smoke_corpus"] = {
            "source_key": corpus.source.source_key,
            "version": corpus.version,
            "sha256": hashlib.sha256(corpus_bytes).hexdigest(),
        }

    rules = [predict_with_rules(poem) for poem in poems]
    rule_report = summarize_predictions(rules)
    rule_report["version"] = RULE_VERSION
    if gold_by_id:
        rule_report["score"] = score_predictions(rules, gold_by_id)
    report["rules"] = rule_report
    if args.model is None:
        return report, 0, None

    predictions, model_config = await run_model(poems, args.model)
    model_report = summarize_predictions(predictions)
    model_report["config"] = model_config
    comparable_ids = {
        result.external_id for result in predictions if result.status in {"ok", "empty"}
    }
    if gold_by_id:
        model_report["score"] = score_predictions(predictions, gold_by_id)
        if len(comparable_ids) < len(poems):
            paired_rules = [result for result in rules if result.external_id in comparable_ids]
            report["rules_on_model_scope"] = score_predictions(paired_rules, gold_by_id)
    report["model"] = model_report
    candidates = None
    failures = len(poems) - len(comparable_ids)
    if args.candidate_output is not None:
        candidates = build_candidate_dataset(
            predictions,
            source_key=manifest.source_key,
            model=args.model,
            manifest_sha256=manifest_hash,
        )
        report["candidate_export"] = {
            "version": candidates.version if candidates else None,
            "records": len(candidates.records) if candidates else 0,
            "labels": sum(len(record.labels) for record in candidates.records) if candidates else 0,
        }
        if candidates is None:
            failures = max(1, failures)
    return report, failures, candidates


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate offline domain label predictions without database access."
    )
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--gold", type=Path, default=DEFAULT_GOLD)
    parser.add_argument(
        "--corpus", type=Path, help="Structured import file for an out-of-gold smoke run."
    )
    parser.add_argument("--limit", type=int, help="Smoke sample size. Defaults to 3 with --corpus.")
    parser.add_argument("--model", help="DeepSeek model ID. With no model, run rules only.")
    parser.add_argument(
        "--predict-only", action="store_true", help="Predict on an unlabeled manifest."
    )
    parser.add_argument(
        "--candidate-output", type=Path, help="Optional pending-import JSON output."
    )
    parser.add_argument("--json-output", type=Path, required=True)
    args = parser.parse_args()
    if args.predict_only and (
        args.manifest is None or args.corpus is not None or args.gold != DEFAULT_GOLD
    ):
        parser.error("--predict-only 必须显式指定采样清单，且仅使用该清单")
    args.manifest = args.manifest or DEFAULT_MANIFEST
    if args.limit is not None and (args.corpus is None or args.limit <= 0):
        parser.error("--limit 仅适用于 --corpus，且必须大于 0")
    if args.model is not None:
        args.model = args.model.strip()
        if not args.model:
            parser.error("--model 不能为空")
    if args.json_output.exists():
        parser.error("输出文件已存在，请为本次运行指定新路径")
    if args.candidate_output is not None:
        if not args.predict_only or args.model is None:
            parser.error("--candidate-output 需要 --predict-only 和 --model")
        if (
            args.candidate_output.exists()
            or args.candidate_output.resolve() == args.json_output.resolve()
        ):
            parser.error("候选文件必须使用另一个新路径")
    try:
        report, failures, candidates = asyncio.run(evaluate(args))
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        with args.json_output.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
        if candidates is not None:
            args.candidate_output.parent.mkdir(parents=True, exist_ok=True)
            with args.candidate_output.open("x", encoding="utf-8") as stream:
                stream.write(candidates.model_dump_json(indent=2) + "\n")
    except (OSError, ValueError) as exc:
        parser.exit(2, f"evaluation failed: {exc}\n")
    print(f"json_output={args.json_output} model_failures={failures}")
    if failures:
        parser.exit(1)


if __name__ == "__main__":
    main()
