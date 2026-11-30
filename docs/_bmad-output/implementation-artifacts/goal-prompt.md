# Goal prompt for the autonomous build run

Paste the text below after the goal command, in a fresh Claude Code session started in `D:\IBE160 Prog m KI\IBE160\AIcoach` with bypass permissions.

---

Build every AIcoach story in G121-naalsund/docs/_bmad-output/implementation-artifacts/sprint-status.yaml autonomously, without asking me anything. You are the orchestrator only: you never write product code yourself.

First read G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md completely. It holds my decisions (scope, order, branches, manual checks, key handling) and wins over everything else. Git runs inside G121-naalsund/.

For each story, in the order in D9 (1.1 → 2.1…2.12 → 1.2…1.8 → Epic 3 → 4 → 5 → 6 → 7 → 8.1…8.5; skip 8.6 and the retrospectives):
1. Make sure you are on the right branch from D9. Create it from the tip of the previous branch when the story is the first on it. If a branch is finished, push it to origin (never main, never force).
2. Set the story (and its epic, if this is the first story) to in-progress in sprint-status.yaml and commit, so the tree is clean.
3. Spawn exactly ONE general-purpose subagent for the story and wait for it. Prompt: "Invoke the skill bmad-build-auto with the args 'Story <X.Y>: <story title> from G121-naalsund/docs/_bmad-output/planning-artifacts/epics.md'. Follow the workflow until it HALTs. It may and must spawn its own subagents, always blocking (never in the background). Do not ask questions. For a user-facing story, the browser check in D12 (playwright-cli against the running app) is part of verification. Finally reply with the HALT status, the spec_file path, the blocking condition (if any), the commits made, the browser check result and any manual checks."
4. Check the result against the spec file's frontmatter status and git log. done → mark done in sprint-status. blocked → follow D11: open an issue in implementation-artifacts/blocked-issues.md, then spawn ONE general-purpose resolver subagent and wait for it, prompt: "Story <X.Y> HALTed blocked (issue BI-<n> in G121-naalsund/docs/_bmad-output/implementation-artifacts/blocked-issues.md, spec <spec_file>). Follow D11 in autonomous-build-decisions.md: find the cause, decide, record every decision in the issue, then invoke the skill bmad-build-auto again for the same story with the decisions in the args. Spawn subagents blocking only. At most two attempts. Leave the tree clean. Reply with the final HALT status, the issue status and the commits." Only if the issue ends unresolved: add the story under "Blocked" in implementation-artifacts/manual-checks.md with a link to the issue, and continue with the next story that does not depend on it. Make sure manual checks are in manual-checks.md. Commit, so the tree is clean.
5. When every story in an epic is done, set the epic to done.

If a subagent halts because of the environment (Docker not running, a dependency or network error), fix the environment once and dispatch the same story again. Never edit product code yourself. Never print, log or commit the contents of .env.

The goal is reached when every story except 8.6 is done or blocked with a recorded reason, all branches are pushed, and the tree is clean. Then write a short summary (done / blocked / pending manual checks, the blocked-issues with their status and every decision marked review or needs author, branches in merge order) to implementation-artifacts/autonomous-run-summary.md, write the session log with the sesjonslogg skill, commit, and push the last branch.
