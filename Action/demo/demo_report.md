# JW-FVLA Control Agent Demo Report

- Day: `2026-04-13`
- Working memory file: `./logs/working_memory/2026-04-13.jsonl`
- Total episodes: `23`

## Review Statistics

- routine_observe_stable: 23

## Truth (post-hoc, from SWPC edited_events)

- enabled: `True`
- min_class: `C1.0`
- horizon_hours: `1`
- evaluated: `23`
- confusion: `{'tp': 0, 'fp': 0, 'tn': 22, 'fn': 1}`

## Experience Prompt

```text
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
```

## Closed-loop Diagram

```mermaid
flowchart TD
    prediction[Prediction_0_or_1] --> policy[RulePolicy]
    policy --> skills[SkillSequence]
    skills --> safety[SafetyGuard]
    safety --> executor[SimExecutor]
    executor --> wm[WorkingMemory]
    wm --> review[DailyReview]
    review --> ltm[LongTermMemory]
    ltm --> nextLoop[NextObservation]
```

## Evidence: 30-image model input

- sample_id: `hourly-control-20260413-000030`
- images_count: `3`
- images_preview: `['/data/shaomf/JW-FVLA/Action/data_runtime/2026-04-13/00/ar/4414/frame_000.png', '/data/shaomf/JW-FVLA/Action/data_runtime/2026-04-13/00/ar/4414/frame_001.png', '/data/shaomf/JW-FVLA/Action/data_runtime/2026-04-13/00/ar/4414/frame_002.png']`
- pred_label: `0`
- pred_prob: `0.9668967889696098`
- wrapper_input_images_count: `unknown`

Raw model text excerpt:

```text

```
