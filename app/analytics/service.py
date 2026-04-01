from __future__ import annotations

from collections import defaultdict
from statistics import mean

from app.models.analytics import PerformanceInsight, PerformanceMetric
from app.storage.repositories import PerformanceInsightRepository, PerformanceMetricRepository


class AnalyticsService:
    def __init__(
        self,
        metric_repository: PerformanceMetricRepository,
        insight_repository: PerformanceInsightRepository,
    ) -> None:
        self.metric_repository = metric_repository
        self.insight_repository = insight_repository

    def ingest_metric(self, metric: PerformanceMetric) -> PerformanceMetric:
        return self.metric_repository.save(metric)

    def summary(self, project_id: str | None = None) -> dict[str, object]:
        metrics = self._filtered_metrics(project_id)
        if not metrics:
            return {"count": 0, "top_dimensions": {}, "best_pairings": []}

        return {
            "count": len(metrics),
            "top_dimensions": {
                "length_band": self._top_dimension(metrics, "duration_band"),
                "content_mode": self._top_dimension(metrics, "content_mode"),
                "format_type": self._top_dimension(metrics, "format_type"),
                "visual_style": self._top_dimension(metrics, "visual_style"),
                "visual_pipeline": self._top_dimension(metrics, "visual_pipeline"),
                "narrator_mode": self._top_dimension(metrics, "narrator_mode"),
                "hook_style": self._top_dimension(metrics, "hook_style"),
            },
            "best_characters": self._best_characters(metrics),
            "best_pairings": self._best_pairings(metrics),
        }

    def generate_insights(self, project_id: str | None = None) -> list[PerformanceInsight]:
        metrics = self._filtered_metrics(project_id)
        if not metrics:
            return []
        insights = [
            self._build_insight(metrics, "duration_band"),
            self._build_insight(metrics, "content_mode"),
            self._build_insight(metrics, "format_type"),
            self._build_insight(metrics, "visual_style"),
            self._build_insight(metrics, "visual_pipeline"),
            self._build_insight(metrics, "narrator_mode"),
            self._build_insight(metrics, "hook_style"),
        ]
        return [self.insight_repository.save(insight) for insight in insights]

    def _filtered_metrics(self, project_id: str | None) -> list[PerformanceMetric]:
        metrics = self.metric_repository.list()
        if project_id:
            metrics = [metric for metric in metrics if metric.project_id == project_id]
        return metrics

    def _composite_score(self, metric: PerformanceMetric) -> float:
        engagement = (metric.likes + metric.comments + metric.shares) / max(metric.views, 1)
        retention = metric.completion_rate or 0.0
        watch = (metric.average_watch_time_seconds or 0.0) / max(metric.video_length_seconds, 1.0)
        return round((engagement * 0.45) + (retention * 0.35) + (watch * 0.2), 4)

    def _top_dimension(self, metrics: list[PerformanceMetric], dimension: str) -> dict[str, float]:
        buckets: dict[str, list[float]] = defaultdict(list)
        for metric in metrics:
            value = getattr(metric, dimension)
            label = value.value if hasattr(value, "value") else str(value)
            buckets[label].append(self._composite_score(metric))
        ranked = sorted(((label, mean(scores)) for label, scores in buckets.items()), key=lambda item: item[1], reverse=True)
        return {label: round(score, 4) for label, score in ranked[:3]}

    def _best_pairings(self, metrics: list[PerformanceMetric]) -> list[dict[str, object]]:
        buckets: dict[str, list[float]] = defaultdict(list)
        for metric in metrics:
            pair = "+".join(sorted(metric.characters_used[:2]))
            buckets[pair].append(self._composite_score(metric))
        ranked = sorted(((pair, mean(scores), len(scores)) for pair, scores in buckets.items()), key=lambda item: item[1], reverse=True)
        return [{"pairing": pair, "score": round(score, 4), "samples": samples} for pair, score, samples in ranked[:5]]

    def _best_characters(self, metrics: list[PerformanceMetric]) -> list[dict[str, object]]:
        buckets: dict[str, list[float]] = defaultdict(list)
        for metric in metrics:
            for character in metric.characters_used:
                buckets[character].append(self._composite_score(metric))
        ranked = sorted(((character, mean(scores), len(scores)) for character, scores in buckets.items()), key=lambda item: item[1], reverse=True)
        return [{"character": character, "score": round(score, 4), "samples": samples} for character, score, samples in ranked[:5]]

    def _build_insight(self, metrics: list[PerformanceMetric], dimension: str) -> PerformanceInsight:
        top = self._top_dimension(metrics, dimension)
        winner, score = next(iter(top.items()))
        project_id = metrics[0].project_id
        label = dimension.replace("_", " ")
        return PerformanceInsight(
            project_id=project_id,
            dimension=dimension,
            winning_value=winner,
            confidence=min(0.95, 0.45 + (len(metrics) * 0.03)),
            evidence_count=len(metrics),
            summary=f"Best-performing {label} so far is '{winner}' with a composite score of {score:.3f}.",
            recommended_prompt_bias=f"Bias upcoming generations toward {label} '{winner}' while still keeping 20-30% exploration.",
            supporting_metrics=top,
        )
