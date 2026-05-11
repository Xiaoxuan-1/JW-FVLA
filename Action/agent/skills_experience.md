# JW-FVLA Control Experience

## Core principles
- Keep prediction and execution decoupled.
- Prefer conservative mode unless multi-source risk is elevated.
- When GOES rises rapidly near C-class threshold, prioritize faster cadence.

## Flare response heuristics
- If GOES shows sustained growth and JW-FVLA top-region probability >= 0.7, switch to `flare_mode`.
- If JW-FVLA indicates several medium-risk regions (>=0.5), prioritize region nearest central meridian first.
- If Qwen fusion gives high confidence for a specific NOAA region, bind tracking target to that region.

## Safety rules
- Do not exceed configured FPS/exposure boundaries.
- Keep command plans short and idempotent.
- If model outputs are missing or malformed, fall back to highest JW-FVLA probability ranking.
## 2026-04-13

Experience Prompt (auto-generated):

## Execution outcomes (online)
- Success captures: 0
- Failed captures: 0
- Control false alarms (pred=0 but flare_mode): 0
- Stable routine observations: 23

## Prediction vs truth (post-hoc)
- Truth source: swpc_edited_events XRA
- Threshold/window: >= C1.0 within 1h
- Confusion (tp/fp/tn/fn): 0/0/22/1
- False alarms (FP): 0
- Missed flares (FN): 1
- Example: sample=hourly-control-20260413-110025 NOAA=4414 pred=0 true=1 event=C1.1@2026-04-13T11:20:00+00:00

- Rule: keep prediction-control decoupled; never generate direct hardware text commands from predictor.
- Reduce missed flares (FN): when prob is borderline, consider short high-cadence probe window to hedge.
## Execution outcomes (online)
- Success captures: 0
- Failed captures: 0
- Control false alarms (pred=0 but flare_mode): 0
- Stable routine observations: 23

## Prediction vs truth (post-hoc)
- Truth source: swpc_edited_events XRA
- Threshold/window: >= C1.0 within 1h
- Confusion (tp/fp/tn/fn): 0/0/22/1
- False alarms (FP): 0
- Missed flares (FN): 1
- Example: sample=hourly-control-20260413-110025 NOAA=4414 pred=0 true=1 event=C1.1@2026-04-13T11:20:00+00:00

- Rule: keep prediction-control decoupled; never generate direct hardware text commands from predictor.
- Reduce missed flares (FN): when prob is borderline, consider short high-cadence probe window to hedge.
## 2026-04-12

Experience Prompt (auto-generated):
- Success captures: 0
- Failed captures: 0
- False alarms: 0
- Stable routine observations: 17
- Rule: keep prediction-control decoupled; never generate direct hardware text commands from predictor.
## 2026-04-14

# Experience Prompt (LLM reflection) — 2026-04-14

## Lessons
- Maintain routine observation parameters (60ms exposure, 10fps) when model probability for label=0 exceeds 0.95.
- Apply conservative tracking mode for active regions during quiet periods to prevent unnecessary actuator strain.
- Validate hourly batch routing continuity by confirming zero safety rejects across consecutive high-confidence negative predictions.
- Use prediction confidence >0.96 as a reliable gate for bypassing elevated monitoring protocols.
- Confirm stable baseline operations when SWPC truth feed reports zero XRA events within the 1-hour horizon.
- Log successful execution of safe_idle (3s) between routine skill chains to verify system readiness.

## Anti-patterns to avoid
- Do not escalate observation cadence when prediction probability for label=0 remains above 0.95.
- Avoid switching tracking targets mid-batch without explicit region transition signals from the fusion layer.
- Never bypass the safe_idle step between skill executions, even during extended quiet periods.
- Do not treat high-confidence negative predictions as permanent; re-evaluate at each hourly boundary.
- Reject manual overrides to exposure or frame rate when SWPC horizon shows zero positive events.
- Prevent latency drift by monitoring execution times; flag any single skill exceeding 200ms for review.

## Guardrails
- Enforce a hard safety reject if prediction probability for label=1 exceeds 0.40 without SWPC XRA confirmation.
- Require safety_passed=true and final_status=success before committing any tracking parameter changes.
- Cap maximum exposure at 60ms and frame rate at 10fps unless a verified C1.0+ XRA event is detected.
- Mandate a 3-second safe_idle buffer after every skill chain to prevent actuator overlap.
- Halt routine observation and trigger alert if consecutive prediction probabilities drop below 0.85 for label=0.
- Validate target region ID against active region registry before executing start_tracking commands.
## 2026-04-15

# Experience Prompt (LLM reflection) — 2026-04-15

## Lessons
- Maintain routine observation mode when model confidence for label=0 exceeds 0.95 and no GOES XRA flux rise is detected.
- Use conservative tracking with 60ms exposure and 10fps as the default baseline during confirmed quiet solar periods.
- Validate hourly batch routing stability by confirming consistent safe_idle execution and sub-200ms skill latencies.
- Leverage perfect true-negative alignment to calibrate C1.0+ event thresholds without lowering sensitivity.
- Confirm system readiness by verifying all four core skills complete successfully before next cycle.

## Anti-patterns to avoid
- Do not escalate to high-cadence modes when prediction probability for label=0 remains above 0.90 without corroborating GOES flux rise.
- Avoid modifying default exposure (60ms) or frame rate (10fps) during routine_observe_stable episodes to prevent sensor saturation.
- Never bypass the 3-second safe_idle interval between skill executions, as it prevents state collision during hourly transitions.
- Do not assume target region persistence across hourly batches without explicit context validation.
- Avoid relaxing safety reject thresholds after consecutive true-negative days; maintain strict C1.0 horizon enforcement.

## Guardrails
- Block all tracking commands if safety_passed flag is false or any prerequisite skill latency exceeds 500ms.
- Enforce conservative tracking mode and 60ms exposure cap until prediction probability for label=1 crosses 0.80.
- Require explicit GOES XRA >= C1.0 confirmation within 1-hour horizon before authorizing flare-response parameter changes.
- Mandate 3-second safe_idle execution after every skill batch to guarantee hardware state reset.
- Reject routine mode overrides if model confidence for label=0 drops below 0.85 without secondary sensor validation.
## 2026-04-16

# Experience Prompt (LLM reflection) — 2026-04-16

## Lessons
- High-confidence negative predictions (pred_prob > 0.97) correctly sustain routine_mode without triggering unnecessary state transitions.
- Conservative tracking mode paired with 3s safe_idle intervals maintains stable pointing and prevents command queue saturation during quiet periods.
- Hourly batch routing reliably preserves baseline monitoring when GOES XRA flux remains below C1.0 for extended durations.
- Zero false positives across 23 consecutive TN episodes validates current threshold calibration for label=0 routing.

## Anti-patterns to avoid
- Do not treat sustained high pred_prob (>0.95) as absolute proof of solar quiescence; always cross-check with real-time GOES rise rates.
- Avoid relying solely on 'hourly batch default routing' without periodic validation against live SWPC edited event feeds.
- Do not bypass safety_passed checks during prolonged TN streaks; quiet periods can mask rapid-onset precursor activity.
- Prevent parameter drift by avoiding conditional exposure/frame-rate updates; enforce idempotent set commands every cycle.

## Guardrails
- Enforce immediate safety reject and mode escalation if pred_prob(label=1) exceeds 0.60, overriding any active routine_mode.
- Require explicit GOES XRA flux confirmation (< C1.0) before permitting downgrade from alert to routine observation.
- Cap consecutive routine_mode executions at 24 hours before forcing a mandatory system diagnostic and sensor recalibration.
- Block tracking mode transitions to 'aggressive' unless safety_passed=true AND pred_prob(label=1) > 0.85.
- Trigger automatic safe_idle fallback if any skill execution latency exceeds 200ms to prevent command pipeline deadlock.
## 2026-04-17

# Experience Prompt (LLM reflection) — 2026-04-17

## Lessons
- When model probability for label=0 exceeds 0.97, default to routine observation mode with conservative tracking to preserve instrument stability during quiet periods.
- Maintain 60ms exposure and 10fps baseline when no flare precursors are detected to ensure consistent data quality without risking sensor saturation.
- Insert a 3-second safe_idle buffer after tracking initialization to guarantee deterministic command sequencing and prevent state collisions.
- Hourly batch routing reliably sustains observation cadence during extended negative prediction windows; retain as primary scheduler.
- Validate truth alignment when confusion matrix shows fp>0 despite high-confidence negative predictions to calibrate decision thresholds.

## Anti-patterns to avoid
- Do not apply identical exposure and frame rate parameters across all active regions when prediction probability variance drops below 0.005.
- Avoid treating clustered prediction probabilities (0.974–0.977) as absolute certainty without cross-checking real-time GOES X-ray flux trends.
- Do not ignore false positive flags in the daily confusion matrix; investigate fp>0 events to prevent threshold drift during low-activity periods.
- Never skip the safe_idle step between tracking setup and observation start, as it prevents command queue overflow during high-latency execution windows.

## Guardrails
- Enforce safety_passed=true validation before executing any tracking or exposure change; auto-reject commands if safety checks fail.
- Trigger alert-mode evaluation immediately if GOES X-ray flux rises above C1.0 or if prediction probability for label=1 exceeds 0.15.
- Cap command execution latency at 200ms per skill; escalate to manual review if latency exceeds threshold to prevent observation gaps.
- Require explicit region validation before start_tracking; abort execution if target_region ID does not match active NOAA AR catalog.
- Maintain a hard floor of 3-second safe_idle between sequential skill executions to guarantee hardware state synchronization.
- Log all fp>0 confusion matrix entries with full context for daily threshold recalibration; do not auto-archive without analyst review.
## 2026-04-18

# Experience Prompt (LLM reflection) — 2026-04-18

## Lessons
- Maintain routine exposure (60ms) and frame rate (10fps) when model prob(label=0) > 0.90 and GOES X-ray flux remains < C1.0.
- Apply conservative tracking mode for high-confidence quiet-sun predictions (p > 0.93) to minimize unnecessary actuator movement.
- Insert 3-second safe idle between routine skill executions to prevent command queue overlap during stable hourly batches.
- Validate target region transitions against solar rotation ephemeris before updating tracking coordinates.
- Treat sustained high-confidence negative predictions (p > 0.95) with zero GOES rise as confirmation to retain default observation cadence.
- Log hourly batch routing decisions with explicit prob thresholds to enable rapid audit during prolonged quiet periods.

## Anti-patterns to avoid
- Do not escalate observation cadence when prob(label=0) > 0.90 and GOES flux is stable; it wastes telemetry bandwidth.
- Avoid bypassing safe_idle intervals during routine skill chains; omitting them risks command queue contention.
- Never assume target region persistence across hourly boundaries without verifying active region ephemeris updates.
- Do not suppress safety checks during high-confidence negative predictions; latent GOES background rise can invalidate model outputs.
- Avoid hardcoding tracking coordinates without cross-referencing real-time AR position telemetry.
- Do not treat sustained quiet periods as permanent; maintain hourly GOES threshold validation to catch rapid onset events.

## Guardrails
- Enforce immediate safety reject and switch to enhanced monitoring if GOES X-ray flux rises above C1.0 within the 1-hour horizon.
- Cap routine observation parameters at 60ms exposure and 10fps unless an explicit safety override authorizes high-cadence mode.
- Require model prob(label=0) >= 0.85 to authorize routine_mode; route to enhanced monitoring if confidence drops below threshold.
- Validate all tracking coordinates against solar limb exclusion zones and active region safety boundaries before execution.
- Halt routine batch execution if any skill latency exceeds 200ms or returns a non-success status, triggering a safe idle fallback.
- Mandate hourly cross-validation of model predictions against real-time SWPC GOES alerts before committing to next batch cycle.
## 2026-04-19

# Experience Prompt (LLM reflection) — 2026-04-19

## Lessons
- Sustain routine_mode when prob(label=0) > 0.90 and GOES XRA flux remains below C1.0.
- Pair conservative tracking with a 3s safe_idle after each hourly batch to maintain instrument stability.
- Confirm execution success by verifying all skill latencies stay under 200ms and safety_passed=true.
- Lock baseline parameters at exposure_ms=60 and fps=10 during high-confidence quiet periods (prob > 0.91).

## Anti-patterns to avoid
- Do not escalate tracking cadence when prob(label=0) > 0.90 and no GOES XRA rise is observed.
- Never omit the safe_idle step between hourly control cycles, regardless of solar quietness.
- Avoid modifying exposure_ms or fps outside baseline values without a positive prediction trigger.
- Prevent manual routing overrides when fusion_reasoning equals 'hourly batch default routing' and safety checks pass.

## Guardrails
- Halt all tracking commands immediately if safety_passed=false or GOES XRA flux crosses C1.0 threshold.
- Enforce a hard 200ms latency ceiling per skill; auto-trigger safe_idle fallback on timeout.
- Require prob(label=0) >= 0.90 to authorize routine_mode; escalate to elevated monitoring if prob drops below 0.85.
- Validate target_region against active AR catalog before start_tracking; reject execution on unverified IDs.
## 2026-04-20

# Experience Prompt (LLM reflection) — 2026-04-20

## Lessons
- Maintain routine_mode when pred_prob(label=0) > 0.95 and GOES XRA flux remains below C1.0 threshold.
- Apply conservative tracking with safe_idle(3s) during confirmed quiet periods to preserve instrument stability.
- Validate hourly batch routing by monitoring execution latency variance < 200ms across sequential episodes.
- Confirm zero false-positive triggers when truth_summary.positive=0 and all safety_passed=true.
- Reuse static exposure_ms=60 and fps=10 when pred_prob remains stable across consecutive hourly cycles.

## Anti-patterns to avoid
- Do not escalate to alert_mode when pred_prob(label=0) > 0.90 without a concurrent GOES XRA flux rise > 10%.
- Never omit safe_idle between sequential skill calls to prevent actuator state collision.
- Avoid executing tracking commands when query_present=false or images_count < 2.
- Do not treat latency_ms > 200 as nominal; flag for pipeline health review before next cycle.
- Reject mode transitions if safety_passed=false, regardless of pred_prob confidence.

## Guardrails
- Enforce safety_passed=true as a hard gate before any set_exposure or start_tracking execution.
- Require pred_prob(label=0) >= 0.95 to maintain routine_mode; otherwise trigger manual review.
- Cap exposure_ms at 60 and fps at 10 during routine observation to prevent sensor saturation.
- Validate target_region against active AR catalog before issuing start_tracking commands.
- Halt execution chain immediately if any skill returns success=false or latency_ms > 300.
## 2026-04-21

# Experience Prompt (LLM reflection) — 2026-04-21

## Lessons
- Maintain conservative tracking (fps=10, exp=60ms) during high-confidence negative predictions to preserve data continuity through undetected C-class events.
- Hourly batch routing sustains stable control loops without execution failures, even when model confidence exceeds 0.96.
- Routine mode execution remains safe and idempotent when exposure and frame rate parameters stay within nominal operational bounds.
- Multi-hour observation stability confirms default routing parameters are robust for quiescent-to-moderate solar conditions.
- Safety gate validation consistently passes when control commands avoid rapid parameter oscillation across consecutive hourly cycles.
- Baseline observation cadence successfully captures continuous context for post-event analysis of missed C1-C4 flares.

## Anti-patterns to avoid
- Do not treat prediction probability >0.95 for label=0 as absolute clearance for routine mode without GOES flux cross-validation.
- Avoid maintaining static observation parameters when real-time GOES 1-8Å background shows sustained upward drift over consecutive cycles.
- Do not suppress high-cadence escalation triggers based solely on model confidence when active region complexity is documented.
- Avoid hard-coding decision thresholds that ignore horizon-aligned ground truth events during model probability plateaus near 0.97.
- Do not assume region stability when consecutive episodes yield identical high-confidence negative predictions without secondary sensor confirmation.
- Avoid routing all episodes to routine mode when SWPC event logs indicate active region evolution within the 1-hour horizon.

## Guardrails
- Force high-cadence mode if GOES 1-8Å flux derivative exceeds 1e-7 W/m²/s over any 15-minute window, regardless of model label.
- Reject routine mode if consecutive hourly predictions show p(label=0) > 0.95 while SWPC logs report active region evolution.
- Enforce exposure cap at 60ms and frame rate floor at 10fps during any undetected C-class flare window to preserve sensor dynamic range.
- Trigger automated safety review if model confidence for label=0 remains >0.96 for >3 consecutive hours without GOES baseline verification.
- Require real-time GOES X-ray flux cross-validation before downgrading observation cadence below conservative tracking parameters.
- Halt automated routine routing if prediction probability variance drops below 0.001 across 4+ hourly cycles, indicating model stagnation.
## 2026-04-22

# Experience Prompt (LLM reflection) — 2026-04-22

## Lessons
- When model prob(label=0) > 0.90 but GOES 1-8Å flux shows a positive derivative, retain high-cadence monitoring instead of routine_mode.
- C-class false negatives cluster during quiet-to-active transitions; require explicit precursor validation before downgrading observation cadence.
- Maintain 60ms exposure and 10fps only when pred_prob(label=0) > 0.95 AND SWPC horizon shows zero active alerts.
- Flag any episode where pred_label=0 with prob>0.90 coincides with a C1.0+ event within the 1-hour horizon for immediate threshold recalibration.

## Anti-patterns to avoid
- Suppressing high-cadence tracking solely on high-confidence negative predictions (prob>0.90) without real-time GOES flux cross-validation.
- Defaulting to conservative tracking when target region exhibits recent C-class history or rising magnetic complexity.
- Ignoring false-negative clusters; 3+ FNs in a 24-hour window signals model calibration drift requiring immediate threshold review.
- Executing safe_idle >3s during active region transit without verifying flat GOES background flux and zero SWPC alerts.

## Guardrails
- If GOES 1-8Å flux rises >10% over 15 minutes, force override to high-cadence mode regardless of model prob(label=0).
- Enforce minimum prob(label=1) threshold of 0.15 for C-class capable regions before approving routine observation parameters.
- Require dual-signal confirmation (model prob + GOES derivative) before executing safe_idle or exposure reduction during active region transit.
- Automatically reject and log any control sequence where safety_passed=true but a C1.0+ event occurs within the 1-hour prediction horizon.
## 2026-04-23

# Experience Prompt (LLM reflection) — 2026-04-23

## Lessons
- High-confidence negative predictions (p>0.90) reliably maintain routine stability when GOES 1-8Å flux remains flat for >60 minutes.
- Conservative tracking parameters (60ms exposure, 10fps) prevent sensor saturation during prolonged quiet-sun intervals.
- Hourly batch routing successfully isolates target regions without cross-triggering during stable observation phases.

## Anti-patterns to avoid
- Do not treat static probability thresholds as absolute truth when model calibration shows systematic overconfidence in label=0 outputs.
- Avoid maintaining routine exposure/frame-rate settings when GOES flux exhibits a sustained >10% rise over 3 consecutive minutes, regardless of model label.
- Do not ignore false-negative episodes where a C-class flare initiates within the 1-hour horizon despite p>0.90 negative predictions.
- Never bypass safety-pass validation when switching observation modes, even if model confidence drops abruptly.

## Guardrails
- Enforce automatic capture-mode escalation if GOES X-ray flux exceeds C1.0 baseline or shows a monotonic rise >5%/min, overriding model label=0.
- Require dual-signal validation (model prob < 0.70 AND GOES derivative > 0) before downgrading from alert to routine observation mode.
- Cap routine observation cycles at 2 consecutive hours without a mandatory model confidence variance check (threshold: <0.01 drift).
- Reject any parameter adjustment that increases exposure >100ms or fps >15 without explicit radiation monitor safety-pass confirmation.
## 2026-04-24

# Experience Prompt (LLM reflection) — 2026-04-24

## Lessons
- High-confidence routine predictions (p>0.95, label=0) consistently sustain stable exposure and tracking without safety violations.
- False positive flare triggers occurred despite high model confidence, indicating that single-model outputs require multi-signal cross-validation.
- Local execution remains robust during upstream API timeouts, but explicit fallback routing must be enforced to prevent unintended mode escalation.

## Anti-patterns to avoid
- Triggering flare_mode based solely on isolated high-probability predictions without verifying concurrent GOES X-ray flux trends.
- Executing aggressive tracking parameters when fusion reasoning logs indicate upstream API timeouts or connection failures.
- Allowing identical probability scores to yield conflicting labels across consecutive hourly batches without implementing decision hysteresis.

## Guardrails
- Require GOES X-ray flux to exceed C1.0 baseline or demonstrate a sustained >15% rise over 5 minutes before authorizing flare_mode transition.
- Enforce a minimum label=1 probability threshold of 0.98 combined with a 2-episode confirmation window before reducing exposure or increasing fps.
- Automatically default to conservative routine_mode and issue a safety reject if any critical telemetry or fusion API returns a timeout or 5xx status.
- Validate target region continuity across hourly batches; reject mode changes if region ID shifts without explicit operator confirmation.
## 2026-04-25

# Experience Prompt (LLM reflection) — 2026-04-25

## Lessons
- Maintain routine parameters (60ms exposure, 10fps, conservative tracking) when model probability for label 0 exceeds 0.95.
- Enforce a 3-second safe_idle interval between sequential skill executions to prevent actuator thermal accumulation.
- Validate hourly batch routing stability by confirming 3-frame context consistency before committing to routine mode.
- Allow automated target region transitions only when prediction confidence remains >0.95 and safety checks pass.
- Use perfect negative days (TN=24, FP=0) to recalibrate baseline latency thresholds for routine skill execution.
- Log hourly prediction probabilities to track model drift; flag if label 0 probability drops below 0.90 during quiet periods.

## Anti-patterns to avoid
- Do not reduce exposure below 60ms or increase frame rate above 10fps during routine mode without explicit safety override.
- Never bypass the 3-second safe_idle interval to accelerate control loops; hardware thermal limits are strict.
- Avoid mode switching based on minor probability fluctuations (<0.03 delta) when label remains 0.
- Do not execute tracking commands if query_present is false or images_count < 3.
- Reject automated target region changes if prediction probability falls below 0.90, regardless of routine status.
- Do not disable horizon monitoring during extended quiet periods; C1.0/XRA thresholds must remain active.

## Guardrails
- Block all skill execution if safety_passed is false or if any single skill latency exceeds 200ms.
- Require GOES XRA flux to remain below C1.0 threshold for at least 1 horizon hour before exiting routine mode.
- Enforce conservative tracking mode as the default; prohibit aggressive tracking without explicit SWPC alert.
- Mandate 3-frame image context validation before every hourly control decision; abort if images_count < 3.
- Trigger automatic safe_idle and alert if model probability for label 0 drops below 0.85 during routine operation.
- Cap routine observation cycles at 24 per day; require manual review if hourly batch routing exceeds this limit.
## 2026-04-26

# Experience Prompt (LLM reflection) — 2026-04-26

## Lessons
- Maintain routine observation (60ms exposure, 10fps, conservative tracking) when flare probability is < 0.97 and GOES X-ray flux remains below C1.0.
- Hourly batch routing reliably sustains stable observation cadence across multiple active regions without manual parameter tuning.
- Conservative tracking mode paired with safe_idle intervals prevents resource exhaustion during prolonged quiescent periods.

## Anti-patterns to avoid
- Do not trigger flare_mode or aggressive tracking when fusion_reasoning contains API timeouts, connection resets, or missing payload data.
- Avoid escalating observation parameters based solely on a single high-probability prediction without corroborating GOES flux rise or secondary sensor consensus.
- Never interpret network fallbacks, default routing failures, or null model outputs as positive flare indicators.

## Guardrails
- Require explicit GOES X-ray flux confirmation (>= C1.0 or positive 10-minute derivative) to authorize flare_mode activation, overriding isolated model probabilities >= 0.97.
- Enforce automatic fallback to routine_mode if external fusion API returns timeout, 5xx status, or empty response within 60 seconds.
- Cap aggressive tracking execution to 15 minutes without confirmed flare peak, then automatically revert to conservative exposure and frame rate.
- Quarantine and log any control episode where fusion_reasoning indicates network failure before executing safety-critical skill chains.
## 2026-04-27

# Experience Prompt (LLM reflection) — 2026-04-27

## Lessons
- Maintain `routine_mode` when `pred_prob` for label=0 exceeds 0.95 and GOES X-ray flux remains below C1.0 threshold.
- Insert `safe_idle` (≥3s) between parameter changes to stabilize actuator response during hourly batch routing.
- Apply `conservative` tracking mode for active regions when `truth_summary.positive == 0` and no SWPC alerts are active.
- Keep baseline `exposure_ms` at 60 and `fps` at 10 during stable, non-flare observation windows to preserve detector health.
- Monitor `pred_prob` variance across consecutive hourly cycles; flag model drift if standard deviation exceeds 0.01.
- Validate `fusion_reasoning` matches expected cadence; default hourly routing is optimal when `confusion.fp` remains ≤1.

## Anti-patterns to avoid
- Do not override `routine_mode` when `pred_prob` > 0.95 for label=0 without explicit GOES flux rise confirmation.
- Avoid reusing identical `target_region` IDs across consecutive hours without verifying SWPC region rotation or decay status.
- Do not suppress `safe_idle` steps to reduce latency; it masks actuator settling time and increases tracking jitter risk.
- Relying solely on `hourly batch default routing` ignores sub-hourly GOES XRA spikes; trigger event-driven polling when `prob` drops below 0.80.
- Do not dismiss a single `fp: 1` in the confusion matrix without auditing the corresponding `pred_prob` and background flux levels.
- Avoid executing redundant `start_tracking` commands when `images_preview` shows zero structural change; it wastes actuator cycles.

## Guardrails
- Reject `start_tracking` if `pred_prob` for label=1 exceeds 0.60 or if `safety_passed` evaluates to false.
- Enforce `safe_idle` minimum of 2 seconds after `set_exposure` or `set_frame_rate` changes to prevent sensor saturation.
- Halt routine observation and trigger `safe_mode` if any skill `latency_ms` exceeds 250ms for two consecutive cycles.
- Cross-validate `target_region` against current SWPC active region lists before execution; reject stale or unlisted IDs.
- Cap `fps` at 15 and `exposure_ms` at 100 during `routine_mode` to prevent detector thermal overload during prolonged quiet periods.
- Require `safety_passed: true` and `final_status: success` for all chained skills before committing to the next hourly control cycle.
## 2026-04-28

# Experience Prompt (LLM reflection) — 2026-04-28

## Lessons
- Sustain routine observation parameters (60ms exposure, 10fps) when model probability for label=0 exceeds 0.95 and GOES X-ray flux remains below C1.0.
- Conservative tracking mode maintains stable telemetry during quiet solar periods with zero false positives across hourly batches.
- Standard 3-second safe_idle intervals are sufficient for system thermal and buffer management during confirmed negative prediction sequences.

## Anti-patterns to avoid
- Do not modify exposure or frame rate when prediction probability fluctuates <0.02 during verified quiet periods (GOES < C1.0).
- Avoid switching from conservative to aggressive tracking without a positive event trigger or explicit safety override.
- Do not compress safe_idle duration below 3s during routine_mode, even when execution latencies consistently fall under 100ms.

## Guardrails
- Enforce routine_mode lock when prediction prob(label=0) >= 0.95 and no GOES XRA rise > C1.0 is detected within the 1-hour horizon.
- Require safety_passed=true validation before executing any start_tracking or exposure adjustment commands.
- Cap frame rate at 10fps and exposure at 60ms for all routine_observe_stable episodes unless a positive flare alert triggers high-cadence protocol.
- Reject any control sequence that attempts to bypass safe_idle when prediction confidence drops below 0.90 or safety checks return false.
## 2026-04-29

# Experience Prompt (LLM reflection) — 2026-04-29

## Lessons
- Retain routine_mode when pred_prob(label=0) >= 0.95 and GOES X-ray flux remains below C1.0.
- Apply conservative tracking consistently across sequential active region transitions during quiet solar periods.
- Maintain fixed 60ms exposure and 10fps frame rate under hourly batch routing to guarantee sub-200ms execution latency.
- Validate baseline probability thresholds using zero false-positive outcomes on event-free observation days.

## Anti-patterns to avoid
- Escalating tracking cadence or exposure when pred_prob(label=0) > 0.95 and GOES flux is stable.
- Overriding conservative tracking parameters during multi-AR handoffs without explicit safety clearance.
- Modifying default exposure/frame_rate when fusion_reasoning indicates 'hourly batch default routing' and no flare precursors exist.
- Triggering manual intervention during stable prediction sequences with <0.02 hourly probability variance.

## Guardrails
- Lock routine_mode when pred_prob(label=0) >= 0.95 and safety_passed=true, regardless of target region changes.
- Block exposure >60ms or fps >10 unless pred_prob(label=1) > 0.70 or GOES X-ray flux exceeds background baseline.
- Require safe_idle execution after every start_tracking command to verify instrument stability before the next cycle.
- Reject mode transitions if truth_summary.positive == 0 and consecutive hourly pred_prob variance < 0.02.
- Mandate safety_passed=true validation prior to committing any set_exposure or set_frame_rate skill execution.
## Lessons
- Maintain routine observation when model confidence for label=0 exceeds 0.95 and GOES X-ray flux remains below C1.0.
- Apply conservative tracking mode across all active regions during confirmed quiet periods to prevent unnecessary slew commands.
- Validate hourly batch routing stability by confirming consistent latency (<200ms) and zero safety rejects over 24 consecutive cycles.
- Retain fixed exposure (60ms) and frame rate (10fps) parameters when truth data confirms zero XRA events above C1.0 threshold.

## Anti-patterns to avoid
- Do not escalate to flare-watch mode when prediction probability for label=0 remains >0.95 and GOES flux shows no upward trend.
- Avoid dynamic exposure adjustments during routine cycles unless a safety reject or GOES C-class alert explicitly triggers a parameter override.
- Do not treat active region transitions as high-risk events requiring mode changes during confirmed quiet periods.
- Prevent unnecessary control loop resets when hourly batch routing completes with zero safety rejects and stable latency.

## Guardrails
- Enforce automatic safety reject and hold routine mode if prediction probability for label=0 drops below 0.85 without concurrent GOES XRA >= C1.0 confirmation.
- Require explicit GOES XRA >= C1.0 alert or model label=1 with p > 0.70 to override conservative tracking parameters.
- Mandate a mandatory system health and calibration check after 24 consecutive successful routine observation cycles.
- Block any exposure or frame rate changes that exceed routine baselines (60ms, 10fps) unless a verified safety override token is present.
## Lessons
- Maintain routine_mode when model probability for label=0 exceeds 0.95 and GOES XRA baseline shows no C1.0+ rise.
- Standardize hourly batch routing to 60ms exposure and 10fps frame rate during quiescent periods to preserve instrument duty cycle.
- Execute conservative tracking mode across rotating target regions when prediction confidence remains >0.96.
- Validate that consistent safety_passed=true across 24 consecutive cycles confirms default parameter sets remain within operational envelopes.

## Anti-patterns to avoid
- Do not override routine_mode or increase frame rate when prediction prob(label=0) > 0.95 and truth_summary reports 0 positive events.
- Avoid switching to aggressive tracking modes during hourly batch routing unless a C1.0+ XRA probability threshold is explicitly breached.
- Never bypass the 3-second safe_idle buffer between skill executions, even during stable observation cycles with low latency.
- Reject manual exposure adjustments that deviate from the 60ms baseline when model confidence exceeds 0.96 and no GOES flux rise is detected.

## Guardrails
- Enforce routine_mode lock when prediction prob(label=0) ≥ 0.95 and GOES XRA flux remains below C1.0 threshold.
- Require safety_passed=true validation before committing any start_tracking or set_exposure skill, regardless of prediction confidence.
- Cap frame rate at 10fps and exposure at 60ms during hourly batch routing unless a positive XRA event triggers escalation protocol.
- Maintain conservative tracking mode for all target region transitions when the 24-hour confusion matrix shows 0 false positives.
- Halt automated skill execution if latency for any single skill exceeds 200ms, even if safety_passed flag is true.
## Lessons
- Sustain routine_mode with 60ms exposure and 10fps when prediction probability >0.95 and GOES flux remains flat.
- Apply conservative tracking across rotating active regions during quiet periods to maintain consistent safety margins.
- Validate model calibration when high-confidence negatives (p>0.96) yield perfect true-negative outcomes over 24-hour windows.
- Retain 3-second safe_idle intervals between hourly batches to ensure system state stability and thermal equilibrium.

## Anti-patterns to avoid
- Do not maintain static exposure/fps settings beyond 12 hours without recalibration to prevent undetected sensor drift.
- Avoid dismissing probability drops from >0.96 to <0.90 as noise; correlate with GOES 1-min flux trends before continuing routine mode.
- Prevent unverified target switching via default routing; always cross-check against real-time magnetogram viability.
- Do not assume sub-200ms latency guarantees hardware health; schedule periodic diagnostic sweeps to catch gradual degradation.

## Guardrails
- Reject routine_mode and escalate to alert if prediction probability <0.95 or GOES 1-min flux slope >0 over 3 consecutive readings.
- Enforce immediate safety reject and tracking halt if any skill latency exceeds 250ms or execution fails twice consecutively.
- Mandate full sensor calibration and parameter re-evaluation after 12 continuous hours of routine_observe_stable cycles.
- Block automatic target region switching if SWPC event horizon indicates >10% C-class flare probability within 2 hours.
- Trigger diagnostic review if consecutive hourly predictions for the same region exhibit probability variance >0.03 without flux change.
## 2026-04-30

# Experience Prompt (LLM reflection) — 2026-04-30

## Lessons
- When pred_prob(label=0) > 0.96 and GOES X-ray flux shows no rise, maintain routine parameters (exposure=60ms, fps=10, conservative tracking).
- Hourly batch routing with stable active regions yields consistent execution latency <200ms when safety gates pass.
- Pair conservative tracking mode with a 3s safe_idle to preserve instrument stability during quiescent solar conditions.

## Anti-patterns to avoid
- Do not bypass real-time GOES flux verification solely on pred_prob(label=0) > 0.95; rapid-onset events can evade model thresholds.
- Avoid assuming 100% historical true-negative rate justifies relaxing safety gate checks during routine batches.
- Do not reuse identical tracking targets across consecutive hourly cycles without validating region rotation or limb proximity.

## Guardrails
- Force safety reject and override routine mode if GOES 1-8Å flux increases >10% within a 5-minute window, regardless of pred_prob.
- Enforce strict safety_passed=true validation before executing set_exposure or start_tracking; default to safe_idle on any gate failure.
- Cap per-skill execution latency at 250ms; trigger immediate safe_idle and diagnostic dump if threshold is breached.
## 2026-05-01

# Experience Prompt (LLM reflection) — 2026-05-01

## Lessons
- Maintain routine observation mode when model confidence for label=0 exceeds 0.95 and GOES X-ray flux remains below C1.0 threshold.
- Insert 3-second safe idle between exposure and frame-rate adjustments to prevent command queue contention during hourly cycles.
- Validate conservative tracking stability by confirming consistent execution latency (<200ms) across all skills during quiet-sun periods.
- Use hourly batch default routing for stable AR monitoring when consecutive prediction probability variance remains <0.01.

## Anti-patterns to avoid
- Do not bypass safety gate validation solely on high prediction probability (p>0.97) without cross-checking real-time GOES X-ray flux trends.
- Avoid hardcoding fixed exposure/frame-rate parameters across consecutive hours if target region morphology shows rapid evolution.
- Prevent silent degradation by flagging episodes where prediction probability drops below 0.90 even if label remains 0.
- Do not assume routine mode success when execution latency exceeds 250ms on any single skill in the control chain.

## Guardrails
- Enforce automatic fallback to safe-idle state if GOES X-ray flux rises above B5.0 within 15 minutes of a routine observation command.
- Reject any control decision where prediction probability falls below 0.85 or safety gate returns a non-pass status.
- Limit continuous conservative tracking on a single AR to 12 hours before requiring manual verification or mode reassessment.
- Mandate cross-validation of model label=0 against SWPC edited events feed before committing to hourly routine cycles.
- Cap maximum execution latency at 200ms per skill; trigger diagnostic hold if exceeded twice consecutively.
## 2026-05-02

# Experience Prompt (LLM reflection) — 2026-05-02

## Lessons
- High-confidence negative predictions (p >= 0.95) reliably sustain routine observation during verified quiet periods (GOES < C1.0).
- Conservative tracking parameters (60ms exposure, 10fps) maintain stable telemetry across multiple active regions without safety violations.
- Consistent 3-second idle intervals between hardware commands prevent queue saturation during hourly batch routing.
- Perfect true-negative alignment (TN=22) confirms model stability when solar X-ray flux remains below event thresholds.

## Anti-patterns to avoid
- Do not reduce exposure or increase frame rate when label=0 probability exceeds 0.95 and GOES flux shows no upward trend.
- Avoid rapid target region switching without conservative mode validation, as it risks pointing instability and data gaps.
- Never omit the safe_idle step between skill executions, even during extended quiet solar conditions.
- Do not treat routine mode as static; continuously cross-check prediction confidence against real-time SWPC event feeds.

## Guardrails
- Enforce routine_mode only when pred_prob(label=0) >= 0.95 AND trailing 60-min GOES X-ray flux < C1.0.
- Hard-cap exposure at 60ms and frame rate at 10fps during routine observation to preserve sensor safety margins.
- Block all start_tracking commands if safety_passed evaluates to false, regardless of model confidence.
- Mandate a minimum 3-second safe_idle between sequential skill executions to guarantee hardware state synchronization.
- Trigger immediate control re-evaluation if pred_prob drops below 0.85 or SWPC issues a C-class+ alert within the 1-hour horizon.
## 2026-05-03

# Experience Prompt (LLM reflection) — 2026-05-03

## Lessons
- Sustain routine observation mode when model probability for label=0 remains >0.95 and GOES XRA flux stays below C1.0 for the full 1-hour horizon.
- Deploy conservative tracking parameters (60ms exposure, 10fps) during confirmed quiescent periods to minimize instrument wear while maintaining data continuity.
- Leverage hourly batch routing with 3-frame context windows to stabilize negative classifications and reduce false-positive triggers.

## Anti-patterns to avoid
- Do not suppress safety validation routines based solely on high-confidence negative predictions (p>0.95); always verify against live GOES telemetry.
- Avoid maintaining fixed exposure/frame-rate settings if GOES XRA flux exhibits a sustained upward trend (>5% per 10 minutes), regardless of model output.
- Do not proceed with routine tracking when query_present=false or image context count falls below 3, as this indicates degraded observational readiness.

## Guardrails
- Require explicit safety_passed=true confirmation before executing any set_exposure, set_frame_rate, or start_tracking skill.
- Immediately transition to safe_idle and trigger model re-evaluation if GOES XRA flux crosses C1.0 or prediction probability drops below 0.85.
- Enforce a hard 200ms latency ceiling per skill execution; abort the sequence and flag for diagnostics if any step exceeds this limit.
## 2026-05-04

# Experience Prompt (LLM reflection) — 2026-05-04

## Lessons
- When pred_prob >= 0.97 and label=0, route to routine_mode with conservative tracking and standard exposure/fps parameters.
- Sequential skill chains (set_exposure -> set_frame_rate -> start_tracking -> safe_idle) execute reliably under 200ms latency per step during stable periods.
- High-confidence negative predictions during quiescent solar conditions safely maintain hourly batch routing without escalation.
- Consistent safety_passed: true across consecutive episodes confirms routine parameter stability for mature active regions.

## Anti-patterns to avoid
- Do not reuse identical target_region identifiers across hourly batches without verifying solar rotation or limb visibility.
- Avoid rigid exposure_ms and fps settings when GOES X-ray flux shows upward trends, regardless of high pred_prob.
- Do not dismiss fp counts in truth summaries; a single false positive indicates model threshold drift requiring recalibration.
- Skipping safe_idle buffers during routine tracking increases risk of command collision if telemetry drops.

## Guardrails
- Block skill execution if safety_passed is false or pred_prob confidence drops below 0.90 for negative labels.
- Require explicit ephemeris validation for target_region before issuing start_tracking commands.
- Trigger automatic fallback to safe idle if any skill latency exceeds 250ms or returns success: false.
- Override routine_mode if real-time GOES flux rises >10% over a 2-hour window, regardless of model label.
- Log and flag any episode where fusion_reasoning defaults to batch routing without cross-referencing current solar event catalogs.
## 2026-05-05

# Experience Prompt (LLM reflection) — 2026-05-05

## Lessons
- Conservative tracking mode with 60ms exposure and 10fps maintains stable telemetry during quiet-sun periods.
- Mandatory 3-second safe_idle after tracking commands prevents actuator drift and thermal stress.
- High-confidence negative predictions (p > 0.97) correctly route to routine observation without unnecessary mode switches.
- Hourly batch routing with consistent 3-frame query inputs provides reliable state validation for stable active regions.

## Anti-patterns to avoid
- Repeated identical probability outputs (~0.974) across cycles indicate potential model saturation or static feature inputs; monitor for probability drift during flux changes.
- Relying solely on hourly batch routing without mid-cycle GOES flux checks risks missing rapid-onset C-class flares within the 1-hour horizon.
- Fixed exposure and frame rate settings may under-sample rapid chromospheric brightening if a flare initiates between scheduled checks.
- Assuming label=0 guarantees safety without cross-referencing real-time SWPC GOES 1-min flux can delay alert escalation.

## Guardrails
- If GOES 1-min X-ray flux rises >10% over 3 consecutive minutes, override routine mode and trigger high-cadence capture regardless of model probability.
- Reject any control decision if prediction.prob falls between 0.45 and 0.55; force conservative idle and request fresh telemetry.
- Enforce safety_passed=true validation before executing start_tracking; abort and log if any actuator latency exceeds 200ms.
- Cap routine observation cycles at 12 consecutive identical predictions before requiring a full sensor recalibration or manual review.
- Always verify target_region visibility and sun-angle constraints before issuing set_exposure or set_frame_rate commands.
## 2026-05-06

# Experience Prompt (LLM reflection) — 2026-05-06

## Lessons
- Maintain routine observation mode when model probability for label=0 exceeds 0.97 and GOES X-ray flux remains below C1.0.
- Apply conservative tracking parameters across all active regions during confirmed quiet-sun intervals to preserve instrument stability.
- Insert a 3-second safe idle between sequential skill executions to prevent command queue saturation and ensure idempotent state transitions.
- Validate hourly batch routing against SWPC XRA baselines before committing to default exposure (60ms) and frame rate (10fps).
- Log prediction confidence bands (0.97-0.98) as a quantitative baseline for quiet-sun operational thresholds.
- Cross-reference target region changes with routine mode to ensure tracking continuity without parameter drift.

## Anti-patterns to avoid
- Do not escalate to high-cadence modes when prediction probability for label=0 remains above 0.95 without explicit GOES flux rise.
- Avoid modifying exposure or frame rate parameters during routine mode unless a safety reject or threshold breach is logged.
- Never bypass the 3-second safe idle between skill executions, even during low-latency quiet periods.
- Do not assume stable tracking across different active regions without verifying pointing offsets in the context payload.
- Reject automatic mode switches triggered solely by minor probability fluctuations (<0.02 delta) without corroborating XRA data.
- Prevent command stacking by ensuring each hourly batch completes all skills before initiating the next cycle.

## Guardrails
- Enforce a hard safety reject if prediction probability for label=0 drops below 0.90 or GOES X-ray flux exceeds C1.0.
- Require explicit safety_passed=true validation before executing any set_exposure or set_frame_rate skill.
- Lock tracking mode to conservative by default; only permit aggressive tracking after dual-confirmation from SWPC alerts and model probability >0.85 for label=1.
- Halt the hourly control loop if any single skill execution latency exceeds 500ms or returns a non-ok status.
- Validate target region coordinates against the latest SWPC active region catalog before issuing start_tracking commands.
- Maintain a rolling 24-hour false-positive counter; trigger manual review if FP count exceeds 2 within any 12-hour window.
## 2026-05-07

# Experience Prompt (LLM reflection) — 2026-05-07

## Lessons
- Maintain routine_mode when pred_prob(label=0) >= 0.97 and GOES background flux remains below C1.0 for >60 min.
- Append safe_idle(seconds=3) after start_tracking to ensure actuator settling and prevent command queue overlap.
- Conservative tracking mode successfully stabilizes pointing on active regions during low-flare activity windows.
- Hourly batch execution with fixed 60ms exposure and 10fps yields consistent telemetry during quiescent solar periods.

## Anti-patterns to avoid
- Do not treat clustered negative probabilities (~0.974-0.977) as permanent quiescence without cross-referencing GOES X-ray trends.
- Avoid static fusion_reasoning tags; validate routing decisions against real-time SWPC event feeds before each hourly cycle.
- Never omit safe_idle during stable periods; mechanical and thermal settling requirements remain constant regardless of activity level.
- Do not bypass safety_passed checks based on high-confidence predictions; always verify live telemetry before committing to routine execution.

## Guardrails
- Enforce routine_mode only when pred_prob(label=0) >= 0.95 AND GOES_1m_flux < C1.0 threshold for the preceding 60 minutes.
- Reject execution if safety_passed == false or if any critical skill latency exceeds 200ms; trigger safe_idle fallback immediately.
- Mandate safe_idle(seconds=3) after every start_tracking call to prevent actuator overshoot and maintain thermal equilibrium.
- Escalate to alert_mode if pred_prob drops below 0.85 or if SWPC reports XRA >= C1.0 within the 1-hour evaluation horizon.
- Validate target_region against current NOAA active region catalogs; reject start_tracking if region ID is unverified or deprecated.
## 2026-05-08

# Experience Prompt (LLM reflection) — 2026-05-08

## Lessons
- Maintain routine observation parameters (60ms exposure, 10fps, conservative tracking) when model confidence for label=0 exceeds 0.95.
- Validate system readiness by confirming all four core skills complete with latency <200ms per hourly cycle.
- Use consistent 3-frame sampling per batch to stabilize negative classification during quiet solar intervals.
- Log hourly routing decisions with explicit fusion reasoning to enable traceability during post-event audits.

## Anti-patterns to avoid
- Do not bypass safety validation checks even when prediction confidence for label=0 exceeds 0.97.
- Avoid treating static fusion reasoning strings as definitive state indicators; verify against real-time GOES X-ray flux trends.
- Prevent routine mode execution if any core skill latency exceeds 200ms, as it indicates potential telemetry degradation.
- Do not ignore false positive alerts (label=1) during quiet periods; always cross-reference with SWPC edited events before escalating.

## Guardrails
- Enforce safety_passed=true gate before committing any start_tracking or exposure adjustment commands.
- Cap routine observation exposure at 60ms and frame rate at 10fps to preserve dynamic range for sudden XRA onset.
- Require explicit target region validation (e.g., NOAA AR number format) before initializing conservative tracking mode.
- Trigger automatic fallback to safe_idle if prediction probability for label=1 crosses 0.50, regardless of current routine state.
- Halt batch execution if consecutive skill failures exceed 2 within a single hourly cycle.
## 2026-05-09

# Experience Prompt (LLM reflection) — 2026-05-09

## Lessons
- Maintain 60ms exposure and 10fps frame rate when model label=0 probability exceeds 0.95 and GOES X-ray flux remains below C1.0.
- Apply conservative tracking mode with a 3-second safe idle buffer during prolonged quiet periods to preserve instrument readiness.
- Cross-validate hourly batch routing against real-time SWPC XRA feeds to confirm zero false negatives during stable solar conditions.
- Monitor per-skill execution latencies; consistent sub-200ms performance indicates reliable control loop stability during routine operations.

## Anti-patterns to avoid
- Do not rely on static batch routing without verifying real-time GOES flux trends or active region morphological evolution.
- Avoid locking routine parameters if model probability for label=0 drops below 0.90 or GOES flux exhibits a sustained positive slope.
- Never bypass safety validation gates during extended quiet periods, as high model confidence can mask emerging pre-flare signatures.
- Do not execute tracking commands without verifying target region ephemeris alignment, even when prediction confidence exceeds 0.97.

## Guardrails
- Trigger immediate safety reject and switch to elevated monitoring if GOES X-ray flux increases >10% over any 15-minute window.
- Require model probability >= 0.95 for label=0 before authorizing routine exposure/frame-rate settings; otherwise default to conservative monitoring.
- Enforce a mandatory 3-second safe idle after any tracking parameter adjustment to verify instrument lock before the next control cycle.
- Block routine mode execution if SWPC truth feed reports any XRA event >= C1.0 within the 1-hour prediction horizon, overriding model output.
- Validate target region ID against the active region catalog prior to each start_tracking call; reject execution if region is unlisted or inactive.
- Cap per-skill execution latency at 250ms; trigger fallback safe state and log diagnostic if any skill exceeds this threshold.
## 2026-05-10

# Experience Prompt (LLM reflection) — 2026-05-10

## Lessons
- Maintain routine observation mode when pred_prob(label=0) > 0.95 and no GOES XRA flux rise is detected.
- Use conservative tracking with 60ms exposure and 10fps during quiet periods to preserve instrument stability.
- Validate hourly batch routing against safety gates before committing to target region tracking.
- Insert 3s safe_idle between skill executions to prevent cumulative thermal load during stable monitoring.
- Treat pred_prob > 0.97 for label=0 as high-confidence baseline for defaulting to routine observation.
- Log and review false positives (label=1 predicted, truth=negative) to recalibrate probability thresholds.

## Anti-patterns to avoid
- Never override routine_mode when pred_prob(label=0) > 0.95 without confirmed GOES XRA flux rise.
- Avoid reducing exposure below 60ms or increasing fps above 10 during quiet periods without safety gate approval.
- Do not omit safe_idle cycles between tracking commands to prevent actuator thermal accumulation.
- Reject automatic routing to new target regions when pred_prob(label=0) exceeds 0.95 and truth feed shows no events.
- Do not treat isolated high-confidence predictions as event triggers without SWPC truth feed cross-validation.
- Never bypass safety_passed checks, even during extended stable observation sequences.

## Guardrails
- Lock to routine_mode when pred_prob(label=0) >= 0.95 and GOES XRA flux remains below C1.0 threshold.
- Require safety_passed=true before executing set_exposure, set_frame_rate, or start_tracking skills.
- Enforce maximum exposure of 60ms and frame rate of 10fps during routine observation mode.
- Mandate a 3s safe_idle interval after every skill execution batch to reset actuator states.
- Cross-validate all mode transitions against SWPC XRA truth feed within a 1-hour horizon window.
- Immediately revert to safe_idle and halt tracking if GOES flux rises unexpectedly or safety gate rejects.
