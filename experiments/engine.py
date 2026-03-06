"""
Experimentation & Learning Engine

Implements a continuous A/B testing system for outbound messaging:
- Manages experiment lifecycle (create → run → analyze → promote)
- Statistical significance testing via chi-squared / Fisher's exact test
- Automatic winner promotion to playbooks
- Self-improving playbook versioning
"""

from __future__ import annotations

import math
import uuid
from datetime import datetime
from typing import Any

import structlog
from scipy import stats

from data_models.schemas import (
    Experiment, ExperimentVariant, ExperimentStatus,
    Playbook, PlaybookType, PlaybookStep, OutreachChannel,
)
from tools.llm_client import llm
from tools.outreach import slack
from config.settings import settings

log = structlog.get_logger("experiments")


PLAYBOOK_UPDATE_PROMPT = """A winning message variant has been identified from an A/B experiment.
Update the playbook to incorporate the winning approach.

WINNING VARIANT:
{winning_variant}

CURRENT PLAYBOOK STEP:
{current_step}

EXPERIMENT CONTEXT:
{experiment_context}

What specifically made this variant win? Describe the principle behind it so we
can apply it broadly, not just copy the specific text.

Return JSON:
{{
  "winning_principle": "...",
  "updated_step_template": "...",
  "updated_subject_template": "...",
  "recommended_hook_style": "...",
  "notes": "..."
}}"""


class ExperimentEngine:
    """
    Manages the full experiment lifecycle for message optimization.
    """

    def __init__(self):
        self.min_sample = settings.experiments.min_sample_size
        self.significance_threshold = settings.experiments.significance_threshold
        self.min_lift = settings.experiments.min_lift_to_promote

    def create_experiment(
        self,
        name: str,
        hypothesis: str,
        variable: str,
        variants: list[dict[str, Any]],
        campaign_id: str | None = None,
        playbook_id: str | None = None,
    ) -> Experiment:
        """Create a new experiment with the given variants."""
        experiment_variants = []
        for i, v in enumerate(variants):
            experiment_variants.append(ExperimentVariant(
                variant_id=v.get("variant_id", str(uuid.uuid4())),
                label=v.get("label", chr(65 + i)),  # A, B, C, D
                description=v.get("description", ""),
                is_control=(i == 0),
            ))

        experiment = Experiment(
            name=name,
            hypothesis=hypothesis,
            variable_tested=variable,
            campaign_id=campaign_id,
            playbook_id=playbook_id,
            variants=experiment_variants,
            status=ExperimentStatus.RUNNING,
        )

        log.info("experiment_created", name=name, variants=len(variants))
        return experiment

    def record_exposure(
        self, experiment: Experiment, variant_id: str
    ) -> None:
        """Record a message send (exposure) for a variant."""
        for v in experiment.variants:
            if v.variant_id == variant_id:
                v.sample_size += 1
                return

    def record_conversion(
        self, experiment: Experiment, variant_id: str
    ) -> None:
        """Record a positive outcome (reply, meeting) for a variant."""
        for v in experiment.variants:
            if v.variant_id == variant_id:
                v.conversions += 1
                v.conversion_rate = (
                    v.conversions / v.sample_size if v.sample_size > 0 else 0
                )
                return

    def analyze(self, experiment: Experiment) -> dict[str, Any]:
        """
        Analyze experiment results using Fisher's exact test.
        Returns significance, winner, and recommendation.
        """
        # Require minimum sample size
        min_size = min(v.sample_size for v in experiment.variants)
        if min_size < self.min_sample:
            return {
                "ready": False,
                "reason": f"Insufficient data (min {self.min_sample}, got {min_size})",
                "recommendation": "continue_experiment",
            }

        # Find control and best performing variant
        control = next((v for v in experiment.variants if v.is_control), experiment.variants[0])
        best = max(experiment.variants, key=lambda v: v.conversion_rate)

        if best.variant_id == control.variant_id:
            return {
                "ready": True,
                "winner": None,
                "recommendation": "keep_control",
                "significance": 1.0,
                "lift": 0.0,
            }

        # Fisher's exact test: control vs best
        table = [
            [control.conversions, control.sample_size - control.conversions],
            [best.conversions, best.sample_size - best.conversions],
        ]

        try:
            _, p_value = stats.fisher_exact(table, alternative="less")
        except Exception:
            p_value = 1.0

        lift = (
            (best.conversion_rate - control.conversion_rate) / control.conversion_rate
            if control.conversion_rate > 0
            else 0
        )

        significant = p_value < self.significance_threshold and lift >= self.min_lift

        log.info(
            "experiment_analyzed",
            name=experiment.name,
            p_value=p_value,
            lift=lift,
            significant=significant,
            best_variant=best.label,
        )

        return {
            "ready": True,
            "winner": best.model_dump() if significant else None,
            "winner_variant_id": best.variant_id if significant else None,
            "control": control.model_dump(),
            "p_value": p_value,
            "lift": lift,
            "significant": significant,
            "recommendation": "promote_winner" if significant else "continue_experiment",
        }

    async def conclude_experiment(
        self, experiment: Experiment, analysis: dict[str, Any]
    ) -> Experiment:
        """Conclude an experiment and optionally promote the winner."""
        experiment.ended_at = datetime.utcnow()
        experiment.significance = analysis.get("p_value", 1.0)

        if analysis.get("significant"):
            winner_id = analysis.get("winner_variant_id")
            experiment.winner_variant_id = winner_id
            experiment.status = ExperimentStatus.COMPLETED

            for v in experiment.variants:
                if v.variant_id == winner_id:
                    v.is_winner = True

            log.info("experiment_winner_found", experiment=experiment.name, winner=winner_id)

            await slack.notify_founder(
                subject=f"🏆 Experiment winner: {experiment.name}",
                body=(
                    f"*Variable tested:* {experiment.variable_tested}\n"
                    f"*Winner:* Variant {analysis.get('winner', {}).get('label', '?')}\n"
                    f"*Lift:* +{analysis.get('lift', 0)*100:.1f}%\n"
                    f"*p-value:* {analysis.get('p_value', 1.0):.4f}\n\n"
                    f"The winning approach is being promoted to the playbook."
                ),
            )
        else:
            experiment.status = ExperimentStatus.COMPLETED

        return experiment

    async def promote_winner_to_playbook(
        self,
        experiment: Experiment,
        winner_variant: ExperimentVariant,
        current_playbook: Playbook,
    ) -> Playbook:
        """
        Update the playbook with the winning variant's approach.
        Creates a new version rather than mutating the current one.
        """
        # Get the winning principle via LLM
        result_text = await llm.acomplete(
            PLAYBOOK_UPDATE_PROMPT.format(
                winning_variant=f"Label: {winner_variant.label}\nDescription: {winner_variant.description}",
                current_step=str(current_playbook.steps[0].model_dump() if current_playbook.steps else {}),
                experiment_context=f"Hypothesis: {experiment.hypothesis}\nVariable: {experiment.variable_tested}",
            ),
            system="You are a sales methodology expert who learns from data.",
        )
        update_data = self._safe_parse(result_text)

        # Create new playbook version
        import copy
        new_playbook = current_playbook.model_copy(deep=True)
        new_playbook.id = str(uuid.uuid4())
        new_playbook.version = current_playbook.version + 1
        new_playbook.promoted_from_experiment = experiment.id
        new_playbook.updated_at = datetime.utcnow()

        # Update step 1 template with winning approach
        if new_playbook.steps:
            new_playbook.steps[0].body_template = update_data.get(
                "updated_step_template",
                new_playbook.steps[0].body_template,
            )
            if new_playbook.steps[0].subject_template:
                new_playbook.steps[0].subject_template = update_data.get(
                    "updated_subject_template",
                    new_playbook.steps[0].subject_template,
                )

        # Deactivate old version
        current_playbook.is_active = False
        experiment.status = ExperimentStatus.WINNER_PROMOTED
        experiment.promoted_at = datetime.utcnow()

        log.info(
            "playbook_updated",
            playbook=new_playbook.name,
            version=new_playbook.version,
            winning_principle=update_data.get("winning_principle", ""),
        )

        return new_playbook

    def _safe_parse(self, text: str) -> dict:
        import json, re
        clean = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()
        start = clean.find("{")
        if start > 0:
            clean = clean[start:]
        try:
            return json.loads(clean)
        except json.JSONDecodeError:
            return {}


class LearningEngine:
    """
    Aggregates learnings across all campaigns and experiments to
    continuously improve messaging playbooks.
    """

    def __init__(self):
        self.experiment_engine = ExperimentEngine()

    async def run_learning_cycle(
        self, campaign_stats: list[dict[str, Any]]
    ) -> dict[str, Any]:
        """
        Process campaign stats, identify winners and losers,
        update playbooks accordingly.
        """
        log.info("learning_cycle_start", campaigns=len(campaign_stats))

        learnings = []
        playbook_updates = []

        from prompts.response_analysis import LEARNING_EXTRACTION_PROMPT

        for stats in campaign_stats:
            if stats.get("emails_sent", 0) < 20:
                continue  # Not enough data

            result_text = await llm.acomplete(
                LEARNING_EXTRACTION_PROMPT.format(
                    persona=stats.get("target_persona", ""),
                    industry=stats.get("target_industry", ""),
                    signal_used=stats.get("signal_trigger", ""),
                    subject_line=stats.get("subject_line", ""),
                    email_hook=stats.get("hook", ""),
                    total_sent=stats.get("emails_sent", 0),
                    reply_rate=stats.get("reply_rate", 0),
                    positive_reply_rate=stats.get("positive_reply_rate", 0),
                    sample_replies=stats.get("sample_replies", ""),
                ),
                system="You are a sales optimization expert analyzing campaign data.",
            )
            learning = self._safe_parse(result_text)
            if learning:
                learnings.append(learning)
                for update in learning.get("playbook_updates", []):
                    if update.get("confidence", 0) > 0.7:
                        playbook_updates.append(update)

        log.info(
            "learning_cycle_complete",
            learnings=len(learnings),
            playbook_updates=len(playbook_updates),
        )

        return {
            "learnings": learnings,
            "playbook_updates": playbook_updates,
            "top_insights": self._extract_top_insights(learnings),
        }

    def _extract_top_insights(self, learnings: list[dict]) -> list[str]:
        insights = []
        for l in learnings:
            insights.extend(l.get("what_worked", []))
        return list(set(insights))[:10]

    def _safe_parse(self, text: str) -> dict:
        import json, re
        clean = re.sub(r"```(?:json)?\s*", "", text).strip().rstrip("`").strip()
        start = clean.find("{")
        if start > 0:
            clean = clean[start:]
        try:
            return json.loads(clean)
        except json.JSONDecodeError:
            return {}
