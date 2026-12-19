# Eval level

Find whether an eval covers the rule.

An eval is a scenario in which a real AI agent uses the tool, with an automatic check of
the result. A Cucumber or other scripted test is a test, not an eval, even when it reads
like a scenario.

Where to look: folders named evals, benchmark, scenarios or agent-tests; scripts that
start an agent or a model; datasets of prompts with expected outcomes; CI jobs that call
a model. For each scenario found, find its automatic check and link it to the Then.

Never run an eval campaign: it costs money and time. Read the scenarios and their checks
only.

Report the verdict, the scenario and check cited with file and line, and the evidence log.
