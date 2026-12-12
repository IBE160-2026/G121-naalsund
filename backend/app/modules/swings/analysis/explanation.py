"""The explanation step's writer interface and its default, the template writer (AD-6, AD-9).

`ExplanationWriter.write(result)` returns the explanation text, the observation text (or None) and
its source. The worker calls the registered writer (`swings.service.register_explanation_writer`)
with a timeout and falls back to `TemplateExplanationWriter` on any error.

The template writer fills `coach.templates.verified_fault` / `coach.templates.no_fault` from the
result and the loaded rule table only: no database, no network. If a placeholder value is missing,
the text is the conservative `"{fault_label}, {band_phrase}."` (or `ui_copy.no_fault_title + "."`).
"""

from typing import Protocol

from aicoach_engine import AnalysisResult, RuleTable

from app.core.rules import get_rule_table
from app.modules.swings.analysis.schemas import ExplanationOut

NO_FAULT = "no_fault"


class ExplanationWriter(Protocol):
    async def write(self, result: AnalysisResult) -> ExplanationOut: ...


def _lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]


def _join(items: list[str]) -> str:
    """`a`, `a and b`, `a, b and c`."""
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


class TemplateExplanationWriter:
    """The default writer: `rules.yaml` templates, `source="template"`."""

    def __init__(self, rules: RuleTable | None = None) -> None:
        self._rules = rules

    @property
    def rules(self) -> RuleTable:
        return self._rules if self._rules is not None else get_rule_table()

    async def write(self, result: AnalysisResult) -> ExplanationOut:
        return self.render(result)

    def render(self, result: AnalysisResult) -> ExplanationOut:
        text = self._no_fault(result) if result.main_finding == NO_FAULT else self._verified_fault(result)
        observation = result.observation.template_text if result.observation is not None else None
        return ExplanationOut(explanation_text=text, observation_text=observation, source="template")

    def _verified_fault(self, result: AnalysisResult) -> str:
        coach = self.rules.coach
        fault = next((f for f in result.faults if f.key == result.main_finding), None)
        rule_fault = self.rules.faults.get(result.main_finding or "")
        fault_label = fault.label if fault is not None else (rule_fault.label if rule_fault else None)
        band = fault.band if fault is not None else None
        band_phrase = getattr(coach.band_phrases, band) if band is not None else None

        values: dict[str, str | None] = {"fault_label": fault_label, "band_phrase": band_phrase}
        if fault is not None:
            chain = {link.role: link.label for link in fault.chain}
            measurement = next((m for m in result.measurements if m.key == fault.deciding_measurement), None)
            evidence = next(
                (
                    e
                    for e in result.evidence
                    if e.kind == "measurement" and e.measurement_key == fault.deciding_measurement
                ),
                None,
            )
            values |= {
                "cause": chain.get("cause"),
                "mechanism": chain.get("mechanism"),
                "display": measurement.display if measurement is not None else None,
                "evidence_id": f"[{evidence.id}]" if evidence is not None else None,
                "drill_name": fault.drill.name if fault.drill is not None else None,
                "mobility_name": fault.mobility.name if fault.mobility is not None else None,
            }
        else:
            values |= dict.fromkeys(("cause", "mechanism", "display", "evidence_id", "drill_name", "mobility_name"))
        if all(values.values()):
            return coach.templates.verified_fault.format(**values)
        label = fault_label or result.main_finding or ""
        return f"{label}, {band_phrase}." if band_phrase else f"{label}."

    def _no_fault(self, result: AnalysisResult) -> str:
        labels = [_lower_first(f.label) for f in result.faults]
        if not labels:
            return self.rules.coach.ui_copy.no_fault_title + "."
        return self.rules.coach.templates.no_fault.format(checked_faults=_join(labels))
