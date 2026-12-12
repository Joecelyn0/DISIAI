"""Deterministic tests for scenario scoring and automatic escalation.

Run from `disiai-backend/`:

    .\\.venv\\Scripts\\python -m unittest discover -s tests -v
"""

from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from engine import (
    Bandwidth,
    DetectedContext,
    Intent,
    Modality,
    Situation,
    Urgency,
    next_escalation_modality,
    recommend,
)
from interaction import (
    SatisfactionAssessment,
    assess_satisfaction_heuristic,
    evaluate_interaction,
)


class ScenarioScoringTest(unittest.TestCase):
    def test_scenario_scores_sum_to_modality_scores(self) -> None:
        context = DetectedContext(
            intent=Intent.TECHNICAL,
            urgency=Urgency.HIGH,
            situation=Situation.HANDS_FREE,
            bandwidth=Bandwidth.HIGH,
            typing_comfortable=False,
            signals=["privat:sendiri"],
            historical_preference=Modality.VOICE,
        )
        result = recommend(context, "Tolong jelaskan kode ini, saya sedang menyetir")
        totals = {
            modality: round(
                sum(
                    values.get(modality, 0.0)
                    for values in result.scenario_scores.values()
                ),
                2,
            )
            for modality in ("text", "voice", "avatar")
        }
        self.assertEqual(totals, result.scores)
        self.assertEqual(result.recommended_modality, Modality.VOICE)
        self.assertTrue(result.active_scenarios)

    def test_explicit_request_hard_override_stays_in_scenario_breakdown(self) -> None:
        context = DetectedContext(
            intent=Intent.TECHNICAL,
            urgency=Urgency.LOW,
            situation=Situation.UNKNOWN,
            bandwidth=Bandwidth.HIGH,
        )
        result = recommend(context, "Tolong pindah ke suara dan bacakan jawabannya")
        self.assertEqual(result.recommended_modality, Modality.VOICE)
        self.assertEqual(result.confidence, 0.95)
        total_voice = round(
            sum(
                values.get("voice", 0.0)
                for values in result.scenario_scores.values()
            ),
            2,
        )
        self.assertEqual(total_voice, result.scores["voice"])


class EscalationLadderTest(unittest.TestCase):
    def test_ladder_moves_one_level_up_and_wraps(self) -> None:
        self.assertEqual(
            next_escalation_modality(Modality.TEXT), Modality.VOICE
        )
        self.assertEqual(
            next_escalation_modality(Modality.VOICE), Modality.AVATAR
        )
        self.assertEqual(
            next_escalation_modality(Modality.AVATAR), Modality.TEXT
        )

    def test_negated_modality_is_skipped(self) -> None:
        self.assertEqual(
            next_escalation_modality(
                Modality.TEXT,
                text="jangan pakai suara",
                bandwidth=Bandwidth.HIGH,
            ),
            Modality.AVATAR,
        )

    def test_low_bandwidth_skips_avatar(self) -> None:
        self.assertEqual(
            next_escalation_modality(
                Modality.VOICE, bandwidth=Bandwidth.LOW
            ),
            Modality.TEXT,
        )


class SatisfactionFallbackTest(unittest.TestCase):
    def test_dissatisfied_phrase(self) -> None:
        result = assess_satisfaction_heuristic(
            "Bukan itu, jawabannya kurang jelas", previous_answer="Jawaban lama"
        )
        self.assertEqual(result.label, "dissatisfied")
        self.assertEqual(result.source, "heuristic")
        self.assertLess(result.score, 0.5)

    def test_satisfied_phrase(self) -> None:
        result = assess_satisfaction_heuristic(
            "Terima kasih, jelas dan membantu", previous_answer="Jawaban lama"
        )
        self.assertEqual(result.label, "satisfied")
        self.assertGreater(result.score, 0.5)

    def test_first_turn_is_not_assessed(self) -> None:
        result = assess_satisfaction_heuristic("Halo", previous_answer=None)
        self.assertEqual(result.label, "neutral")
        self.assertEqual(result.source, "none")

    def test_neutral_follow_up_does_not_reset(self) -> None:
        result = assess_satisfaction_heuristic(
            "Lalu bagaimana langkah berikutnya?", previous_answer="Jawaban lama"
        )
        self.assertEqual(result.label, "neutral")


class InteractionEscalationTest(unittest.TestCase):
    def test_fifth_dissatisfied_response_auto_switches_one_level(self) -> None:
        state: dict[str, object] = {"dissatisfaction_streak": 0}

        def save_state(**values: object) -> None:
            state.update(values)

        dissatisfied = SatisfactionAssessment(
            label="dissatisfied",
            score=0.2,
            source="heuristic",
            reason="Pesan memuat penanda ketidakpuasan.",
            signals=["lexicon:dissatisfied:bukan itu"],
        )

        with (
            patch(
                "interaction.settings",
                SimpleNamespace(
                    interaction_dissatisfaction_threshold=5,
                    interaction_auto_switch_enabled=True,
                ),
            ),
            patch("interaction.assess_satisfaction", return_value=dissatisfied),
            patch("interaction.get_interaction_state", side_effect=lambda _: state),
            patch("interaction.save_interaction_state", side_effect=save_state),
        ):
            results = [
                evaluate_interaction(
                    "conversation-test",
                    user_text="Bukan itu, jawabannya kurang jelas.",
                    current_modality=Modality.TEXT,
                    previous_answer="Jawaban sebelumnya.",
                )
                for _ in range(5)
            ]

        self.assertTrue(all(result["auto_switch"] is None for result in results[:4]))
        self.assertEqual(
            [result["dissatisfaction_streak"] for result in results[:4]],
            [1, 2, 3, 4],
        )
        self.assertEqual(
            results[4]["auto_switch"]["from_modality"], "text"
        )
        self.assertEqual(results[4]["auto_switch"]["to_modality"], "voice")
        self.assertEqual(results[4]["auto_switch"]["trigger_streak"], 5)
        self.assertEqual(results[4]["dissatisfaction_streak"], 0)
        self.assertEqual(state["modality"], "voice")


if __name__ == "__main__":
    unittest.main()
