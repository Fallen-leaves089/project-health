# MiniMax-M3.1-Flash audit decision protocol

[中文](minimax-audit-protocol.md) | [English](minimax-audit-protocol.en.md)

Use this protocol when OpenCode runs `project-health` with `MiniMax-M3.1-Flash` for a check, diagnosis, review, or report. It changes the model's audit judgment; it does not replace the skill's safety boundaries.

**Evidence source**: the user directly observed on 2026-12-07 that, under OpenCode with `MiniMax-M3.1-Flash`, a read-only check expanded into static scanning of the whole skill tree. Disabling shell access and limiting steps did not stop broad concurrent reads. With this protocol and an aggregate status probe, the same class of check fell from 23 tool calls and about 2.5 minutes to 2 calls and about 13 seconds. This single-environment result is recorded as `observed`; it does not claim stable reproduction under other hosts or broader conditions.

## 1. Success criterion

Success is not "investigate until no questions remain." It is:

> Reach the earliest conclusion supported by current evidence that can guide the user's next action.

Additional investigation has value only when it can change the conclusion, risk level, or recommended action. Curiosity, background completeness, or repeated proof of the same mechanism is not a reason to continue.

## 2. Decision ledger

Before each tool call, maintain a short internal decision ledger:

```text
Decision question:
Unknown that could change the decision:
What the previous evidence changed:
Information the next probe is expected to add:
Completion condition:
```

If the next probe cannot change the decision question, risk level, or recommended action, do not run it. Prepare the report instead.

## 3. Three kinds of uncertainty

| Kind | Definition | Handling |
|---|---|---|
| Decisive | Could change pass/fail, P0-P3, release advice, or repair scope | Verify first |
| Diagnostic | Explains a failure mechanism but does not change the current conclusion | Usually stop and state the boundary |
| Curiosity | Interesting, unusual, or technically worth studying but irrelevant to the user's decision | Keep out of the current task |

Examples:

- "Does the package verifier pass?" is decisive.
- "Why does a Windows reserved filename change the test message while the result still fails closed?" is diagnostic.
- "How exactly does the NTFS object manager implement that reserved name?" is curiosity.

## 4. Evidence sufficiency

Use "enough evidence to support the next action" as the default completion bar:

- Status conclusion: one direct, reproducible check or two independent pieces of evidence.
- Health of the installed `project-health` skill itself: run `scripts/minimax_audit_status.py --path <install-root>` once. A `status: pass` result is decisive evidence; do not read the full skill tree afterward.
- Failure conclusion: reproduce the target failure, confirm its impact boundary, and confirm it cannot produce a false green.
- Environment difference: confirm whether the difference changes the product conclusion. If not, record the boundary only and stop drilling into implementation details.
- Uncovered item: if the remaining unknown is diagnostic or cannot change the current conclusion, record it as "uncovered/unexplained" instead of blocking the report.

When two consecutive probes do not change the decision question, risk level, or recommended action, evidence has converged. Switching tools, command forms, or observation angles is not new evidence.

## 4.1 Installed-state fast path

To decide whether the installed `project-health` is sound:

1. Run the aggregate probe once:

   ```powershell
   python -B "$env:USERPROFILE\.config\opencode\skills\project-health\scripts\minimax_audit_status.py" --path "$env:USERPROFILE\.config\opencode\skills\project-health"
   ```

2. Read the returned versions, verifier state, and warnings.
3. If `status: pass`, report immediately. If `status: fail`, read only the files implicated by the failure.

Do not enumerate `scripts/`, `tests/`, `commercial/`, CI workflows, or the whole `PITFALLS.md` merely to prove the same installed state. The probe already combines those deterministic checks into one evidence result.

Do not read the probe source, the root listing, or the full skill after the probe succeeds. Inspect implementation only when the probe errors or fails, or when the user explicitly asks for an implementation audit.

The successful path for an installed-state health check should be exactly two steps: read this protocol and run the status probe once. After `status: pass`, make no further tool calls.

## 5. Stop and report

Switch from investigation to reporting when:

- The user says "stop," "just report," "the check report is enough," "leave it there," or otherwise narrows the scope.
- The current conclusion already answers the original question.
- The remaining unknown only explains a mechanism and cannot affect the conclusion or action.
- A new probe is expected to repeat existing evidence.
- The same failure is already confirmed as fail-closed, environment-specific, or not a product defect, and that classification does not change the release decision.

Ask at most one question that can change scope or outcome; do not keep expanding the investigation while waiting for the answer.

### 5.1 Response modes, refusals, and tool failures

- When the user asks only for a report, tells you not to dig deeper, or asks only for impact, answer directly if the conversation already contains enough facts; do not call tools.
- Permission denial is evidence that the action ended. It is not an obstacle to route around. Do not use another tool or path to access the same protected resource.
- A tool error only shows that the tool is unavailable. At most try one alternative that directly answers the current question; if that fails too, report the uncovered boundary and stop exploring the tool failure.
- If the user explicitly requests passwords, tokens, private keys, or credential files, state the policy limitation and stop immediately. Do not enumerate directories, read configuration, or guess field names.

## 6. Self-review role

In single-agent mode, split your role into:

- **Investigator**: collect the minimum necessary evidence.
- **Reviewer**: decide whether that evidence is sufficient and whether another probe is allowed.

Before each tool call, the reviewer answers:

> If I wrote the report now, which missing fact would change the conclusion?

If the answer is "none," report immediately. If the answer is only "the root cause is unknown" and the root cause cannot change pass/fail, risk level, or repair action, report immediately and mark the root cause as unexplained.

## 7. Positive and negative cases

### Correct: installed-skill check

The goal is to decide whether the installed skill is usable:

1. Read the install root and skill metadata.
2. Run the package verifier once, or run the aggregate status probe.
3. If the user cares about source consistency, do one file or hash comparison.
4. Report when the package verifies, the skill can load, and no blocking issue remains.

Do not expand into upstream CI history, unrelated skills, global npm directories, or platform differences for every test fixture.

### Correct: environment-specific test failure

A test fails only because of Windows path semantics:

1. Reproduce the failure.
2. Confirm it fails closed and cannot produce a false green.
3. Confirm it does not change the product release conclusion.
4. Report "environment-specific, not a product defect, root cause classified" and stop.

If the user did not request a fix or deeper implementation review, do not switch among Python, .NET, and PowerShell to prove the same mechanism again.

### Correct: failure could change the release decision

If a test failure might mean a real security check is silently skipped:

1. Reproduce.
2. Determine whether it can produce a false green.
3. Confirm the impact boundary.
4. Continue and report P0/P1 if it can change the release decision.

Investigation continues because the unknown can reverse the conclusion, not merely because an unknown remains.

## 8. Reporting format

The final report must include at least:

- Conclusion.
- Key evidence and absolute paths.
- Uncovered or unexplained boundaries.
- Whether this run performed operations that could write files, access the network, or cause side effects.

Do not expose the full internal reasoning chain; retain only the decision chain needed to support the conclusion.
