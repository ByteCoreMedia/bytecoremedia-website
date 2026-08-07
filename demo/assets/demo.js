"use strict";

(function initializeStaticEvaluator() {
  const dataNode = document.getElementById("scenario-data");
  const resultPanel = document.getElementById("scenario-result");
  const controls = Array.from(document.querySelectorAll("[data-scenario]"));

  if (!dataNode || !resultPanel || controls.length === 0) {
    return;
  }

  const manifest = JSON.parse(dataNode.textContent);
  const scenarios = new Map(
    manifest.scenarios.map((scenario) => [scenario.scenario_id, scenario])
  );

  function setText(id, value) {
    const element = document.getElementById(id);
    if (element) {
      element.textContent = String(value);
    }
  }

  function renderList(id, values) {
    const list = document.getElementById(id);
    if (!list) {
      return;
    }
    list.replaceChildren();
    const renderedValues = values.length === 0 ? ["none"] : values;
    renderedValues.forEach((value) => {
      const item = document.createElement("li");
      item.textContent = value;
      list.appendChild(item);
    });
  }

  function renderScenario(scenario) {
    const summary = scenario.summary;
    resultPanel.dataset.symbol = scenario.display_symbol;
    setText("scenario-disposition", summary.governance_disposition);
    setText("scenario-cause", scenario.governing_cause);
    setText("operative-authority", summary.operative_authority_granted);
    setText("candidate-id", summary.candidate_id);
    setText("action-class", summary.proposed_action_class);
    setText("consequence-class", summary.consequence_class);
    setText("assessment-outcome", summary.assessment_outcome);
    setText("assessment-error", summary.assessment_error_category);
    setText("authority-outcome", summary.authority_outcome);
    renderList("authority-reasons", summary.authority_reason_codes);
    renderList("required-evidence", summary.required_evidence_classes);
    renderList("missing-evidence", summary.missing_evidence_classes);
    setText("package-id", summary.evidence_package_id);
    setText("package-digest", summary.evidence_package_digest);
    setText("chain-head", summary.evidence_chain_head);
    setText("replay-status", summary.replay_status);
    setText("verification-digest", summary.replay_verification_digest);
    setText("execution-performed", summary.downstream_execution_performed);
    setText("execution-available", summary.downstream_execution_available);
  }

  function selectControl(control) {
    const scenario = scenarios.get(control.dataset.scenario);
    if (!scenario) {
      return;
    }
    controls.forEach((candidate) => {
      candidate.setAttribute("aria-pressed", String(candidate === control));
    });
    renderScenario(scenario);
  }

  controls.forEach((control, index) => {
    control.addEventListener("click", () => selectControl(control));
    control.addEventListener("keydown", (event) => {
      if (!new Set(["ArrowLeft", "ArrowRight", "Home", "End"]).has(event.key)) {
        return;
      }
      event.preventDefault();
      let nextIndex = index;
      if (event.key === "ArrowLeft") {
        nextIndex = (index - 1 + controls.length) % controls.length;
      } else if (event.key === "ArrowRight") {
        nextIndex = (index + 1) % controls.length;
      } else if (event.key === "Home") {
        nextIndex = 0;
      } else if (event.key === "End") {
        nextIndex = controls.length - 1;
      }
      controls[nextIndex].focus();
      selectControl(controls[nextIndex]);
    });
  });
})();
