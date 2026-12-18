---
description: Adversarial security test as a pentester and AI red teamer. Threat model, abuse cases, attack on the local dev site, findings RT-xx with severity, retest. Modes plan, build, diff, retest. Own, local or test targets only.
argument-hint: '<plan|build|diff|retest> <slug | PR | path>'
---

Read `.agents/skills/red-team/SKILL.md` and execute it for: $ARGUMENTS

Hard limits of the skill apply without exception: only the local dev site (`http://localhost:8000`,
site `dev.localhost`) or an explicitly named test instance, never production, test data only,
non-destructive, no commit or push, the attack runs as an isolated subagent that gets paths and the
threat model only.
