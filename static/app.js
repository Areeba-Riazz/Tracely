/**
 * Tracely - Frontend Application Logic
 * Cybernetic Flight Recorder & Attribution Engine
 */

(function () {
  'use strict';

  // State Management
  const state = {
    currentTab: 'briefing',
    currentCaseId: 'laptop',
    currentMode: 'cached',
    scenarios: {},
    currentScenario: null,
    currentDiagnosis: null,
    config: null,
    fleetData: null,
    evalData: null,
  };

  // DOM Elements Cache
  const elements = {
    tabs: document.querySelectorAll('.nav-tab-btn'),
    views: document.querySelectorAll('.screen-view'),
    headerStatusDot: document.getElementById('header-status-dot'),
    headerStatusText: document.getElementById('header-status-text'),
    btnOpenHonesty: document.getElementById('btn-open-honesty'),
    btnCloseHonesty: document.getElementById('btn-close-honesty'),
    honestyDrawerBackdrop: document.getElementById('honesty-drawer-backdrop'),
    
    // Briefing
    btnHeroInvestigate: document.getElementById('btn-hero-investigate'),
    btnHeroFleet: document.getElementById('btn-hero-fleet'),
    btnHeroEval: document.getElementById('btn-hero-eval'),
    btnBrandHome: document.getElementById('btn-brand-home'),

    // Investigation
    caseButtons: document.querySelectorAll('.case-btn[data-case]'),
    btnModeCached: document.getElementById('btn-mode-cached'),
    btnModeLive: document.getElementById('btn-mode-live'),
    btnRunDiagnose: document.getElementById('btn-run-diagnose'),
    btnDiagnoseText: document.getElementById('btn-diagnose-text'),
    caseFileBanner: document.getElementById('case-file-banner'),
    caseHeaderId: document.getElementById('case-header-id'),
    caseStatusChip: document.getElementById('case-status-chip'),
    caseModeBadge: document.getElementById('case-mode-badge'),
    caseTaskText: document.getElementById('case-task-text'),
    caseFailureNote: document.getElementById('case-failure-note'),
    traceStepCount: document.getElementById('trace-step-count'),
    traceTimelineNodes: document.getElementById('trace-timeline-nodes'),
    causalThreadSvg: document.getElementById('causal-thread-svg'),
    causalThreadPath: document.getElementById('causal-thread-path'),
    diagnosisStageLabel: document.getElementById('diagnosis-stage-label'),
    candidatesContainer: document.getElementById('candidates-container'),
    confirmedSolutionBox: document.getElementById('confirmed-solution-box'),
    solutionFixText: document.getElementById('solution-fix-text'),
    codeRegressionTest: document.getElementById('code-regression-test'),
    btnCopyRegression: document.getElementById('btn-copy-regression'),
    alsoSufficientNote: document.getElementById('also-sufficient-note'),
    alsoSufficientStep: document.getElementById('also-sufficient-step'),
    alsoSufficientRoot: document.getElementById('also-sufficient-root'),
    unresolvedBanner: document.getElementById('unresolved-banner'),
    unresolvedText: document.getElementById('unresolved-text'),
    
    // Checklist items
    stageStepRead: document.getElementById('stage-step-read'),
    stageStepSearch: document.getElementById('stage-step-search'),
    stageStepReplay: document.getElementById('stage-step-replay'),
    stageStepReport: document.getElementById('stage-step-report'),

    // Fleet
    statTotalRuns: document.getElementById('stat-total-runs'),
    statVerifiedRuns: document.getElementById('stat-verified-runs'),
    statUnresolvedRuns: document.getElementById('stat-unresolved-runs'),
    priorityFixText: document.getElementById('priority-fix-text'),
    fleetBarsList: document.getElementById('fleet-bars-list'),
    selectedCauseTitle: document.getElementById('selected-cause-title'),
    causeRunCount: document.getElementById('cause-run-count'),
    runsTableBody: document.getElementById('runs-table-body'),

    // Evaluation
    evalMetaN: document.getElementById('eval-meta-n'),
    evalMetaDate: document.getElementById('eval-meta-date'),
    evalMetaModel: document.getElementById('eval-meta-model'),
    evalBaseStep: document.getElementById('eval-base-step'),
    evalBaseReplay: document.getElementById('eval-base-replay'),
    evalStagedStep: document.getElementById('eval-staged-step'),
    evalStagedType: document.getElementById('eval-staged-type'),
    evalStagedReplay: document.getElementById('eval-staged-replay'),
    evalRigorNote: document.getElementById('eval-rigor-note'),
    serverWakeupBanner: document.getElementById('server-wakeup-banner'),

    // Custom Modal
    btnOpenCustomModal: document.getElementById('btn-open-custom-modal'),
    customModal: document.getElementById('custom-trace-modal'),
    btnCloseCustomModal: document.getElementById('btn-close-custom-modal'),
    btnCancelCustom: document.getElementById('btn-cancel-custom'),
    btnSubmitCustom: document.getElementById('btn-submit-custom'),
    customTaskInput: document.getElementById('custom-task-input'),
    customStepsInput: document.getElementById('custom-steps-input'),
    customExpectedInput: document.getElementById('custom-expected-input'),
    
    srAnnouncements: document.getElementById('sr-announcements')
  };

  function announce(msg) {
    if (elements.srAnnouncements) {
      elements.srAnnouncements.textContent = msg;
    }
  }

  // =========================================================================
  // Navigation / Tabs
  // =========================================================================
  function switchTab(targetTab) {
    state.currentTab = targetTab;

    elements.tabs.forEach(btn => {
      const isTarget = btn.getAttribute('data-tab') === targetTab;
      btn.classList.toggle('active', isTarget);
      btn.setAttribute('aria-selected', isTarget ? 'true' : 'false');
    });

    elements.views.forEach(view => {
      view.classList.toggle('active', view.id === `view-${targetTab}`);
    });

    window.location.hash = targetTab;
    announce(`Switched to ${targetTab} tab`);

    if (targetTab === 'fleet' && !state.fleetData) {
      loadFleet();
    } else if (targetTab === 'evaluation' && !state.evalData) {
      loadEval();
    } else if (targetTab === 'investigation') {
      setTimeout(updateCausalThread, 100);
    }
  }

  // =========================================================================
  // Health & Config & Wakeup Watcher
  // =========================================================================
  let wakeupTimer = null;
  let firstRequestCompleted = false;

  function startWakeupTimer() {
    if (firstRequestCompleted) return;
    wakeupTimer = setTimeout(() => {
      if (!firstRequestCompleted && elements.serverWakeupBanner) {
        elements.serverWakeupBanner.classList.remove('hidden');
      }
    }, 5000);
  }

  function dismissWakeupBanner() {
    firstRequestCompleted = true;
    if (wakeupTimer) {
      clearTimeout(wakeupTimer);
      wakeupTimer = null;
    }
    if (elements.serverWakeupBanner) {
      elements.serverWakeupBanner.classList.add('hidden');
    }
  }

  async function checkHealthAndConfig() {
    startWakeupTimer();
    try {
      const [hRes, cRes] = await Promise.all([
        fetch('/api/health'),
        fetch('/api/config')
      ]);
      const health = await hRes.json();
      const config = await cRes.json();
      dismissWakeupBanner();
      state.config = config;

      const isLive = health.llm === 'live';
      elements.headerStatusDot.className = `status-dot ${isLive ? 'live' : 'cached'}`;
      elements.headerStatusText.textContent = isLive 
        ? `LLM: Live (${config.model || 'OpenAI-compat'})` 
        : `LLM: Cached Verification Mode`;

      if (!isLive) {
        state.currentMode = 'cached';
        updateModeButtons();
      }
    } catch (e) {
      dismissWakeupBanner();
      elements.headerStatusDot.className = 'status-dot cached';
      elements.headerStatusText.textContent = 'LLM: Offline / Cached Fallback';
    }
  }

  function updateModeButtons() {
    elements.btnModeCached.classList.toggle('active', state.currentMode === 'cached');
    elements.btnModeLive.classList.toggle('active', state.currentMode === 'live');
    elements.caseModeBadge.textContent = `MODE: ${state.currentMode.toUpperCase()}`;
  }

  // =========================================================================
  // Investigation / Case Files
  // =========================================================================
  async function loadScenario(scenarioId) {
    state.currentCaseId = scenarioId;
    state.currentDiagnosis = null;

    // Reset UI state
    elements.caseButtons.forEach(btn => {
      btn.classList.toggle('active', btn.getAttribute('data-case') === scenarioId);
    });

    resetDiagnosisUI();

    try {
      const res = await fetch(`/api/scenarios/${scenarioId}`);
      if (!res.ok) throw new Error('Failed to load scenario');
      const data = await res.json();
      state.currentScenario = data;
      renderScenario(data);
    } catch (err) {
      console.error(err);
      alert('Could not load scenario details.');
    }
  }

  function renderScenario(scenario) {
    elements.caseHeaderId = document.getElementById('case-header-id');
    if (elements.caseHeaderId) {
      elements.caseHeaderId.textContent = `CASE FILE · ${scenario.id.toUpperCase()}`;
    }
    elements.caseTaskText.textContent = `Task: ${scenario.task}`;
    elements.caseFailureNote.textContent = `Symptom: ${scenario.failure_summary}`;
    elements.traceStepCount.textContent = `${scenario.steps.length} Steps`;

    elements.caseFileBanner.className = 'case-file-banner';
    elements.caseStatusChip.className = 'verdict-banner-chip status-failed';
    elements.caseStatusChip.textContent = 'STATUS: FAILED RUN (UNATTRIBUTED)';

    // Render Timeline Nodes
    elements.traceTimelineNodes.innerHTML = '';
    scenario.steps.forEach((step, idx) => {
      const isLast = idx === scenario.steps.length - 1;
      const node = document.createElement('div');
      node.className = `timeline-node ${isLast ? 'failure-node' : ''}`;
      node.id = `trace-step-node-${step.id}`;

      // Node Pin
      const pin = document.createElement('div');
      pin.className = 'node-pin';
      pin.textContent = String(step.id).padStart(2, '0');

      // Card
      const card = document.createElement('div');
      card.className = 'node-content-card';

      const header = document.createElement('div');
      header.className = 'node-header';

      const typePill = document.createElement('span');
      typePill.className = `step-type-pill type-${step.type}`;
      typePill.textContent = step.type.replace('_', ' ');

      header.appendChild(typePill);

      const bodyCode = document.createElement('div');
      bodyCode.className = 'node-body-code';
      // Securely insert text to prevent prompt injection / XSS
      bodyCode.textContent = step.content;

      card.appendChild(header);
      card.appendChild(bodyCode);

      node.appendChild(pin);
      node.appendChild(card);
      elements.traceTimelineNodes.appendChild(node);
    });

    hideCausalThread();
  }

  function resetDiagnosisUI() {
    elements.candidatesContainer.innerHTML = `
      <div style="font-size: 0.85rem; color: var(--muted); text-align: center; padding: 2.5rem 1rem;">
        Click <strong>Run Diagnosis</strong> above to analyze the execution trace, generate counterfactual patches, and run deterministic verification.
      </div>
    `;
    elements.confirmedSolutionBox.style.display = 'none';
    elements.unresolvedBanner.style.display = 'none';
    elements.diagnosisStageLabel.textContent = 'Awaiting Execution';

    // Reset Checklist
    [elements.stageStepRead, elements.stageStepSearch, elements.stageStepReplay, elements.stageStepReport].forEach(el => {
      el.className = 'checklist-item';
      el.querySelector('.checklist-icon').textContent = '○';
    });

    hideCausalThread();
  }

  async function runDiagnosis() {
    if (!state.currentScenario) return;

    elements.btnRunDiagnose.disabled = true;
    elements.btnDiagnoseText.textContent = 'Diagnosing...';
    announce('Starting diagnosis pipeline');

    // Visual Staged Progression
    setChecklistStage('read');
    elements.diagnosisStageLabel.textContent = 'Reading trace...';

    const scenarioId = state.currentScenario.id;
    const mode = state.currentMode;

    try {
      // Simulate real-time forensic progress feel
      await new Promise(r => setTimeout(r, 250));
      setChecklistStage('search');
      elements.diagnosisStageLabel.textContent = 'Searching candidate hypotheses...';

      const endpoint = scenarioId === 'custom' 
        ? '/api/diagnose/custom' 
        : `/api/diagnose/${scenarioId}?mode=${mode}`;

      let res;
      if (scenarioId === 'custom') {
        res = await fetch(endpoint, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(state.currentScenario)
        });
      } else {
        res = await fetch(endpoint, { method: 'POST' });
      }

      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || `Diagnosis request failed (${res.status})`);
      }

      setChecklistStage('replay');
      elements.diagnosisStageLabel.textContent = 'Executing counterfactual replay...';
      await new Promise(r => setTimeout(r, 300));

      const diagnosis = await res.json();
      state.currentDiagnosis = diagnosis;

      setChecklistStage('report');
      elements.diagnosisStageLabel.textContent = 'Attribution complete';

      renderDiagnosis(diagnosis);
      announce('Diagnosis complete');
    } catch (err) {
      console.error(err);
      alert(`Diagnosis Error: ${err.message}`);
      resetDiagnosisUI();
    } finally {
      elements.btnRunDiagnose.disabled = false;
      elements.btnDiagnoseText.textContent = 'Run Diagnosis';
    }
  }

  function setChecklistStage(stage) {
    if (stage === 'read') {
      elements.stageStepRead.className = 'checklist-item active';
      elements.stageStepRead.querySelector('.checklist-icon').textContent = '▶';
    } else if (stage === 'search') {
      elements.stageStepRead.className = 'checklist-item done';
      elements.stageStepRead.querySelector('.checklist-icon').textContent = '✓';
      elements.stageStepSearch.className = 'checklist-item active';
      elements.stageStepSearch.querySelector('.checklist-icon').textContent = '▶';
    } else if (stage === 'replay') {
      elements.stageStepRead.className = 'checklist-item done';
      elements.stageStepSearch.className = 'checklist-item done';
      elements.stageStepRead.querySelector('.checklist-icon').textContent = '✓';
      elements.stageStepSearch.querySelector('.checklist-icon').textContent = '✓';
      elements.stageStepReplay.className = 'checklist-item active';
      elements.stageStepReplay.querySelector('.checklist-icon').textContent = '▶';
    } else if (stage === 'report') {
      [elements.stageStepRead, elements.stageStepSearch, elements.stageStepReplay, elements.stageStepReport].forEach(el => {
        el.className = 'checklist-item done';
        el.querySelector('.checklist-icon').textContent = '✓';
      });
    }
  }

  function renderDiagnosis(diagnosis) {
    elements.caseModeBadge.textContent = `MODE: ${diagnosis.mode.toUpperCase()}`;
    
    // Render Candidate Cards
    elements.candidatesContainer.innerHTML = '';
    
    if (diagnosis.attempts.length === 0) {
      elements.candidatesContainer.innerHTML = `
        <div style="font-size: 0.82rem; color: var(--muted); padding: 1rem;">
          No candidates generated for this trace.
        </div>
      `;
    }

    diagnosis.attempts.forEach((attempt, index) => {
      const cand = attempt.candidate;
      const isConfirmed = attempt.verdict === 'confirmed';

      const card = document.createElement('div');
      card.className = `candidate-card ${isConfirmed ? 'confirmed' : 'rejected'}`;

      // Top row
      const top = document.createElement('div');
      top.className = 'candidate-top';

      const badge = document.createElement('div');
      badge.className = 'candidate-badge';
      badge.textContent = `Candidate #${index + 1} · Step ${cand.step} (${cand.failure_type.replace(/_/g, ' ')})`;

      const chip = document.createElement('span');
      chip.className = `verdict-chip ${isConfirmed ? 'chip-confirmed' : 'chip-rejected'}`;
      chip.textContent = isConfirmed ? 'CONFIRMED BY REPLAY' : 'REJECTED BY CHECKER';

      top.appendChild(badge);
      top.appendChild(chip);

      // Evidence
      const evBox = document.createElement('div');
      evBox.className = 'candidate-field';
      const evLabel = document.createElement('span');
      evLabel.className = 'field-label';
      evLabel.textContent = `Evidence Quote (Confidence: ${cand.confidence})`;
      const evVal = document.createElement('div');
      evVal.className = 'field-val-quote';
      evVal.textContent = cand.evidence;
      evBox.appendChild(evLabel);
      evBox.appendChild(evVal);

      // Proposed Correction
      const corrBox = document.createElement('div');
      corrBox.className = 'candidate-field';
      const corrLabel = document.createElement('span');
      corrLabel.className = 'field-label';
      corrLabel.textContent = 'Counterfactual Patch (Step Replacement)';
      const corrVal = document.createElement('div');
      corrVal.className = 'field-val-correction';
      corrVal.textContent = cand.corrected_content;
      corrBox.appendChild(corrLabel);
      corrBox.appendChild(corrVal);

      // Replay Answer
      const repBox = document.createElement('div');
      repBox.className = 'candidate-field';
      const repLabel = document.createElement('span');
      repLabel.className = 'field-label';
      repLabel.textContent = 'Replay Execution Result';
      const repVal = document.createElement('div');
      repVal.className = 'replay-result-box';
      repVal.textContent = attempt.replay_answer;
      repBox.appendChild(repLabel);
      repBox.appendChild(repVal);

      card.appendChild(top);
      card.appendChild(evBox);
      card.appendChild(corrBox);
      card.appendChild(repBox);

      elements.candidatesContainer.appendChild(card);
    });

    // Check if root cause confirmed
    if (diagnosis.root_cause) {
      elements.caseFileBanner.className = 'case-file-banner confirmed';
      elements.caseStatusChip.className = 'verdict-banner-chip status-confirmed';
      elements.caseStatusChip.textContent = `STATUS: ROOT CAUSE CONFIRMED (STEP ${diagnosis.root_cause.step})`;

      // Show Solution & Regression Test
      elements.confirmedSolutionBox.style.display = 'flex';
      elements.unresolvedBanner.style.display = 'none';
      elements.solutionFixText.textContent = diagnosis.suggested_fix || 'Fix verified by counterfactual replay.';
      elements.codeRegressionTest.textContent = diagnosis.regression_test || '# No regression test generated';

      // Also sufficient
      if (diagnosis.also_sufficient && diagnosis.also_sufficient.length > 0) {
        elements.alsoSufficientNote.style.display = 'block';
        elements.alsoSufficientStep.textContent = diagnosis.also_sufficient.join(', ');
        elements.alsoSufficientRoot.textContent = diagnosis.root_cause.step;
      } else {
        elements.alsoSufficientNote.style.display = 'none';
      }

      // Highlight Culprit Node
      highlightCulpritNode(diagnosis.root_cause.step);
    } else {
      // Unresolved
      elements.caseFileBanner.className = 'case-file-banner unverified';
      elements.caseStatusChip.className = 'verdict-banner-chip status-unverified';
      elements.caseStatusChip.textContent = 'STATUS: UNVERIFIED (ALL CANDIDATES REJECTED)';

      elements.confirmedSolutionBox.style.display = 'none';
      elements.unresolvedBanner.style.display = 'flex';
      elements.unresolvedText.textContent = diagnosis.limitations.find(l => l.includes('unverified') || l.includes('No candidate')) ||
        'Replay rejected every candidate hypothesis. No candidate could be verified by deterministic checking.';

      hideCausalThread();
    }
  }

  function highlightCulpritNode(stepId) {
    // Clear previous
    document.querySelectorAll('.timeline-node').forEach(n => {
      n.classList.remove('culprit-node');
      const badge = n.querySelector('.step-culprit-badge');
      if (badge) badge.remove();
    });

    const culpritNode = document.getElementById(`trace-step-node-${stepId}`);
    if (culpritNode) {
      culpritNode.classList.add('culprit-node');
      const header = culpritNode.querySelector('.node-header');
      if (header && !header.querySelector('.step-culprit-badge')) {
        const badge = document.createElement('span');
        badge.className = 'step-culprit-badge';
        badge.innerHTML = '⚡ Verified Root Cause';
        header.appendChild(badge);
      }
    }

    updateCausalThread();
  }

  // Draw Animated SVG Causal Thread between failure and culprit
  function updateCausalThread() {
    if (!state.currentDiagnosis || !state.currentDiagnosis.root_cause) {
      hideCausalThread();
      return;
    }

    const culpritStep = state.currentDiagnosis.root_cause.step;
    const culpritPin = document.querySelector(`#trace-step-node-${culpritStep} .node-pin`);
    const failurePin = document.querySelector('.timeline-node.failure-node .node-pin');

    if (!culpritPin || !failurePin || !elements.causalThreadSvg || !elements.causalThreadPath) {
      hideCausalThread();
      return;
    }

    const svgRect = elements.causalThreadSvg.getBoundingClientRect();
    const cRect = culpritPin.getBoundingClientRect();
    const fRect = failurePin.getBoundingClientRect();

    // Coordinates relative to SVG
    const startX = fRect.left - svgRect.left + fRect.width / 2;
    const startY = fRect.top - svgRect.top + fRect.height / 2;
    const endX = cRect.left - svgRect.left + cRect.width / 2;
    const endY = cRect.top - svgRect.top + cRect.height / 2;

    // Draw an elegant curved arc linking failure back to culprit
    const curveOffset = Math.max(30, Math.abs(startY - endY) * 0.3);
    const d = `M ${startX} ${startY} C ${startX - curveOffset} ${startY}, ${endX - curveOffset} ${endY}, ${endX} ${endY}`;

    elements.causalThreadPath.setAttribute('d', d);
    elements.causalThreadPath.style.display = 'block';
  }

  function hideCausalThread() {
    if (elements.causalThreadPath) {
      elements.causalThreadPath.style.display = 'none';
      elements.causalThreadPath.setAttribute('d', '');
    }
  }

  // =========================================================================
  // Fleet Screen
  // =========================================================================
  async function loadFleet() {
    try {
      const res = await fetch('/api/fleet');
      if (!res.ok) throw new Error('Failed to load fleet');
      const data = await res.json();
      state.fleetData = data;
      renderFleet(data);
    } catch (e) {
      console.error(e);
    }
  }

  function renderFleet(fleet) {
    elements.statTotalRuns.textContent = fleet.total;
    elements.statVerifiedRuns.textContent = fleet.verified;
    elements.statUnresolvedRuns.textContent = fleet.unresolved;

    // Priority fix
    if (fleet.top_verified_cause) {
      const topName = fleet.top_verified_cause.cause.replace(/_/g, ' ');
      const topCount = fleet.top_verified_cause.count;
      elements.priorityFixText.textContent = `
        "${topName}" is responsible for ${topCount} verified failures (${Math.round((topCount / fleet.total) * 100)}% of fleet). Prioritize root-cause guard in search/retrieval tool filtering.
      `;
    } else {
      elements.priorityFixText.textContent = 'No verified causes recorded in current fleet data.';
    }

    // Render Bars
    elements.fleetBarsList.innerHTML = '';
    const maxCount = Math.max(...fleet.groups.map(g => g.count), 1);

    fleet.groups.forEach((group, idx) => {
      const isUnresolved = group.cause === 'unresolved';
      const isTop = idx === 0 && !isUnresolved;
      const pct = Math.round((group.count / fleet.total) * 100);
      const widthPct = Math.round((group.count / maxCount) * 100);

      const row = document.createElement('div');
      row.className = 'bar-row';
      row.setAttribute('data-cause', group.cause);

      const meta = document.createElement('div');
      meta.className = 'bar-meta';

      const label = document.createElement('span');
      label.className = 'bar-label';
      label.textContent = isUnresolved ? 'Unresolved (Unverified by replay)' : group.cause.replace(/_/g, ' ');

      const count = document.createElement('span');
      count.className = 'bar-count';
      count.textContent = `${group.count} runs (${pct}%)`;

      meta.appendChild(label);
      meta.appendChild(count);

      const track = document.createElement('div');
      track.className = 'bar-track';

      const fill = document.createElement('div');
      fill.className = `bar-fill ${isUnresolved ? 'bar-unresolved' : (isTop ? 'bar-top' : '')}`;
      fill.style.width = `${widthPct}%`;

      track.appendChild(fill);
      row.appendChild(meta);
      row.appendChild(track);

      row.addEventListener('click', () => {
        document.querySelectorAll('.bar-row').forEach(b => b.classList.remove('active'));
        row.classList.add('active');
        loadFleetRuns(group.cause);
      });

      elements.fleetBarsList.appendChild(row);
    });

    // Auto-select first cause
    if (fleet.groups.length > 0) {
      const first = elements.fleetBarsList.querySelector('.bar-row');
      if (first) {
        first.classList.add('active');
        loadFleetRuns(fleet.groups[0].cause);
      }
    }
  }

  async function loadFleetRuns(cause) {
    elements.selectedCauseTitle.textContent = cause.replace(/_/g, ' ');
    elements.runsTableBody.innerHTML = '<tr><td colspan="5" style="text-align:center;padding:1rem;">Loading runs...</td></tr>';

    try {
      const res = await fetch(`/api/fleet/runs?cause=${cause}`);
      const data = await res.json();
      elements.causeRunCount.textContent = `${data.runs.length} Runs`;
      
      elements.runsTableBody.innerHTML = '';
      if (data.runs.length === 0) {
        elements.runsTableBody.innerHTML = '<tr><td colspan="5" style="text-align:center;color:var(--muted);">No runs found for this cause.</td></tr>';
        return;
      }

      data.runs.forEach(run => {
        const tr = document.createElement('tr');
        
        const tdId = document.createElement('td');
        tdId.style.fontFamily = 'var(--font-mono)';
        tdId.textContent = run.id;

        const tdTask = document.createElement('td');
        tdTask.textContent = run.task;

        const tdFail = document.createElement('td');
        tdFail.textContent = run.failure_summary;

        const tdStep = document.createElement('td');
        tdStep.style.fontFamily = 'var(--font-mono)';
        tdStep.textContent = run.root_step !== null ? `Step ${run.root_step}` : 'None';

        const tdVer = document.createElement('td');
        const chip = document.createElement('span');
        chip.className = `badge-tag ${run.verified ? 'badge-tag' : 'badge-prototype'}`;
        if (run.verified) {
          chip.style.background = 'rgba(61, 220, 151, 0.15)';
          chip.style.color = 'var(--ok)';
          chip.style.border = '1px solid var(--ok)';
          chip.textContent = 'VERIFIED';
        } else {
          chip.textContent = 'UNVERIFIED';
        }
        tdVer.appendChild(chip);

        tr.appendChild(tdId);
        tr.appendChild(tdTask);
        tr.appendChild(tdFail);
        tr.appendChild(tdStep);
        tr.appendChild(tdVer);

        elements.runsTableBody.appendChild(tr);
      });
    } catch (e) {
      console.error(e);
      elements.runsTableBody.innerHTML = '<tr><td colspan="5" style="color:var(--fail);">Failed to load runs</td></tr>';
    }
  }

  // =========================================================================
  // Evaluation Screen
  // =========================================================================
  async function loadEval() {
    try {
      const res = await fetch('/api/eval');
      const data = await res.json();
      state.evalData = data;
      renderEval(data);
    } catch (e) {
      console.error(e);
    }
  }

  function renderEval(data) {
    if (data.status === 'missing') {
      elements.evalMetaN.textContent = 'Not yet run';
      elements.evalMetaDate.textContent = 'N/A';
      elements.evalMetaModel.textContent = 'N/A';
      return;
    }

    elements.evalMetaN.textContent = `${data.n} variants`;
    elements.evalMetaDate.textContent = data.date || '2026-10-04';
    elements.evalMetaModel.textContent = data.model || 'Open-weight LLM';

    if (data.methods) {
      const base = data.methods.single_pass_baseline;
      const staged = data.methods.staged_replay;

      if (base) {
        elements.evalBaseStep.textContent = `${(base.step_accuracy * 100).toFixed(1)}%`;
        if (elements.evalBaseReplay) {
          elements.evalBaseReplay.textContent = 'n/a (not tested)';
        }
      }
      if (staged) {
        elements.evalStagedStep.textContent = `${(staged.step_accuracy * 100).toFixed(1)}%`;
        elements.evalStagedType.textContent = `${(staged.failure_type_accuracy * 100).toFixed(1)}%`;
        elements.evalStagedReplay.textContent = `${(staged.replay_confirmed_rate * 100).toFixed(1)}%`;
      }

      if (elements.evalRigorNote && base && staged) {
        const stagedPct = (staged.step_accuracy * 100).toFixed(1);
        const basePct = (base.step_accuracy * 100).toFixed(1);
        const sampleN = data.n || 24;
        elements.evalRigorNote.textContent = `Replay-confirmed rate is not accuracy. It is the share of proposed interventions that made the deterministic checker pass, and the replay model is given the correct environment facts. Step accuracy for the staged method (${stagedPct}%) was lower than the single-pass baseline (${basePct}%) on this small test; in the meeting scenario, correcting the plan step also rescued the run, so more than one step was sufficient. The value of the method is verification and an explicit Unresolved outcome, not higher step accuracy. Sample: ${sampleN} synthetic variants from 3 scenario templates; results will not generalize without testing on public benchmarks such as Who&When.`;
      }
    }
  }

  // =========================================================================
  // Honesty Drawer & Custom Trace Modal
  // =========================================================================
  function toggleHonestyDrawer(open) {
    elements.honestyDrawerBackdrop.classList.toggle('open', open);
    if (open) {
      elements.btnCloseHonesty.focus();
    }
  }

  function toggleCustomModal(open) {
    elements.customModal.classList.toggle('open', open);
  }

  async function handleCustomTraceSubmit() {
    const task = elements.customTaskInput.value.trim();
    const stepsRaw = elements.customStepsInput.value.trim();
    const expected = elements.customExpectedInput.value.trim();

    if (!task) {
      alert('Please enter a task description.');
      return;
    }

    let steps;
    try {
      steps = JSON.parse(stepsRaw);
      if (!Array.isArray(steps)) throw new Error('Steps must be an array.');
    } catch (e) {
      alert('Steps must be valid JSON array of objects: [{"id":1,"type":"plan","content":"..."}]');
      return;
    }

    const customScenario = {
      id: 'custom',
      title: 'Custom User Trace',
      task: task,
      failure_summary: 'Custom trace provided for forensic attribution.',
      steps: steps,
      world_facts: 'No environment facts provided.',
      checker: 'check_substring',
      expected_answer: expected
    };

    state.currentScenario = customScenario;
    state.currentCaseId = 'custom';
    toggleCustomModal(false);
    switchTab('investigation');
    renderScenario(customScenario);
    runDiagnosis();
  }

  // =========================================================================
  // Event Listeners Initialization
  // =========================================================================
  function initEvents() {
    // Navigation
    elements.tabs.forEach(btn => {
      btn.addEventListener('click', () => switchTab(btn.getAttribute('data-tab')));
    });

    if (elements.btnBrandHome) {
      elements.btnBrandHome.addEventListener('click', () => switchTab('briefing'));
    }

    // Hero buttons
    if (elements.btnHeroInvestigate) {
      elements.btnHeroInvestigate.addEventListener('click', () => switchTab('investigation'));
    }
    if (elements.btnHeroFleet) {
      elements.btnHeroFleet.addEventListener('click', () => switchTab('fleet'));
    }
    if (elements.btnHeroEval) {
      elements.btnHeroEval.addEventListener('click', () => switchTab('evaluation'));
    }

    // Case Buttons
    elements.caseButtons.forEach(btn => {
      btn.addEventListener('click', () => loadScenario(btn.getAttribute('data-case')));
    });

    // Mode Buttons
    elements.btnModeCached.addEventListener('click', () => {
      state.currentMode = 'cached';
      updateModeButtons();
    });
    elements.btnModeLive.addEventListener('click', () => {
      state.currentMode = 'live';
      updateModeButtons();
    });

    // Run Diagnose
    elements.btnRunDiagnose.addEventListener('click', runDiagnosis);

    // Copy Regression Test
    elements.btnCopyRegression.addEventListener('click', () => {
      const code = elements.codeRegressionTest.textContent;
      navigator.clipboard.writeText(code).then(() => {
        const orig = elements.btnCopyRegression.innerHTML;
        elements.btnCopyRegression.textContent = 'Copied!';
        setTimeout(() => { elements.btnCopyRegression.innerHTML = orig; }, 2000);
      });
    });

    // Honesty Drawer
    elements.btnOpenHonesty.addEventListener('click', () => toggleHonestyDrawer(true));
    elements.btnCloseHonesty.addEventListener('click', () => toggleHonestyDrawer(false));
    elements.honestyDrawerBackdrop.addEventListener('click', (e) => {
      if (e.target === elements.honestyDrawerBackdrop) toggleHonestyDrawer(false);
    });

    // Custom Modal
    elements.btnOpenCustomModal.addEventListener('click', () => toggleCustomModal(true));
    elements.btnCloseCustomModal.addEventListener('click', () => toggleCustomModal(false));
    elements.btnCancelCustom.addEventListener('click', () => toggleCustomModal(false));
    elements.btnSubmitCustom.addEventListener('click', handleCustomTraceSubmit);

    // Escape Key
    window.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        toggleHonestyDrawer(false);
        toggleCustomModal(false);
      }
    });

    // Window Resize -> Recompute SVG Causal Thread Path
    window.addEventListener('resize', () => {
      if (state.currentTab === 'investigation') {
        updateCausalThread();
      }
    });

    // Hash change
    window.addEventListener('hashchange', () => {
      const h = window.location.hash.replace('#', '');
      if (['briefing', 'investigation', 'fleet', 'evaluation'].includes(h)) {
        switchTab(h);
      }
    });
  }

  // Initialize
  async function init() {
    initEvents();
    await checkHealthAndConfig();

    const initialHash = window.location.hash.replace('#', '');
    if (['briefing', 'investigation', 'fleet', 'evaluation'].includes(initialHash)) {
      switchTab(initialHash);
    } else {
      switchTab('briefing');
    }

    // Pre-load default scenario (laptop)
    await loadScenario('laptop');
  }

  document.addEventListener('DOMContentLoaded', init);
})();
