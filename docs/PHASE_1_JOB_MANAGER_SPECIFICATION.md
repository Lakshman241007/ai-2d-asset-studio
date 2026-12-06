# Phase 1 — Background Job Manager Specification

## 1. Purpose

Introduce a lightweight local job system that future media processing and AI operations can use without freezing the desktop UI.

## 2. Scope

Phase 1 delivers:
- Job model and state transitions.
- Job runner abstraction.
- Background execution.
- Progress and status signals.
- Safe cancellation where supported.
- Job history in memory or local persistence if already justified by the current architecture.
- UI job/activity presentation.

Do not implement a distributed queue, worker service, cloud scheduler, or complex retry framework.

## 3. State machine

```text
queued -> running -> succeeded
                  -> failed
                  -> cancelling -> cancelled
queued -> cancelled
```

Invalid transitions must be rejected or ignored with explicit tests and clear behavior.

## 4. Job contract

A job should expose:
- id
- kind
- display_name
- status
- progress: 0..100 or unknown
- message
- created_at
- started_at
- finished_at
- error_summary
- cancellable

Progress must be monotonic unless the job explicitly defines a phase-based progress model. Unknown progress must not be represented as 0% if that would mislead the user.

## 5. Execution rules

- UI thread must never execute the job's long-running body.
- Use QThread, QObject workers, QThreadPool/QRunnable, or another Qt-safe approach.
- All UI updates must arrive through queued Qt signals.
- Do not access widgets from worker threads.
- Cancellation must use a cooperative token/event.
- A task that cannot safely cancel must report cancellable=false.
- Exceptions must be captured and converted to safe job failure information.
- Worker cleanup and shutdown must be deterministic.

## 6. Testing

Test:
- Queued to running.
- Successful completion.
- Failure and error propagation.
- Progress update.
- Cancellation before start.
- Cooperative cancellation while running.
- Invalid state transition.
- Worker cleanup.
- UI remains responsive during a test job.

Use deterministic test jobs. Do not rely on arbitrary long sleeps where synchronization primitives can be used.

## 7. Future compatibility

Later media import, FFmpeg extraction, image processing, validation, and export modules should be able to submit jobs through a stable application-level interface without depending on specific UI widgets.
