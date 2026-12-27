# CiteMe: Project Plan

A proposal for a multi-agent system for AI-era search visibility · December 2026

## The pitch

People increasingly get answers from AI assistants without opening a website. A business can do well in traditional search and still be missing from those answers. **CiteMe is a team of agents that finds out why, fixes the content, and tests whether the fix made a difference.**

The key idea is a closed loop with proof: **measure, diagnose, fix, verify, publish, measure again.** No draft goes live without passing automated checks and human approval.

| Term | Goal | What CiteMe measures |
| --- | --- | --- |
| SEO | Be found by search engines | Technical audit score |
| AEO | Be the direct answer | Share of questions answered clearly on the page |
| GEO | Be cited by AI assistants | Citation rate and brand mention rate |
| Agentic SEO | Agents do the optimisation work | Time and cost per improved page |

## Architecture

```
Orchestrator (ADK 2.0 graph) -- finds agents via Agent Registry
  |  A2A
  |-- Auditor       technical SEO and answer gaps
  |-- GEO Monitor   asks AI models, records citations
  |-- Writer        drafts fixes from a verified fact sheet
  |-- Guard         blocks unsafe input and output
  `-- Judge         scores drafts against a rubric
Human approval -> Publish
Langfuse traces every step
```

The AEO work is split between the Auditor (finding gaps) and the Writer (filling them), which keeps the number of services manageable.

## Safety and quality

**Guard (can this be allowed?)** Simple code checks run first, then an LLM guard. It covers prompt injection hidden in web pages, claims not found in the fact sheet, personal data, competitor defamation and keyword stuffing.

**Judge (how good is it?)** It scores accuracy, directness, completeness, brand tone and readability. A failed draft goes back to the Writer at most twice, then to a person.

**Evals.** A fixed set of normal, difficult and malicious cases, scored automatically. I will hand-label a sample to check how often the judge and guard agree with a human.

## Upgrading agents safely

Every agent has a version in its Agent Card and prompts are versioned in Langfuse. A new version replaces the old one only if it passes all safety cases, scores at least as well on quality and stays within the cost limit. Otherwise the old version stays, so rollback is simple.

## Proving it works

1. Record a baseline before changing anything.
2. Improve half of the test pages and leave the other half unchanged as a control.
3. Ask each of 20 questions several times, on a fixed schedule.
4. Compare the two groups and report the result, even if the change is small.

This is a small experiment, so it can suggest an effect but not prove one. Indexing delays and model updates can also move the numbers.

## Success targets

These are proposed targets, to be adjusted after the baseline.

- No critical safety case gets through the test set.
- The judge agrees with human labels at least 80% of the time.
- Every run is traceable in Langfuse, with cost and latency.
- At least one agent upgrade is shown with a before-and-after comparison.

Citation rate is reported but has no target, because it is outside our direct control.

## Eight-week roadmap

This assumes about 10 to 12 hours a week.

| Week | Deliverable |
| --- | --- |
| 1 | Test website, fact sheet, questions, baseline |
| 2 | Auditor agent in ADK, traced in Langfuse |
| 3 | Writer and Judge, first evals |
| 4 | Guard and malicious test cases |
| 5 | GEO Monitor, content published on test pages |
| 6 | A2A services and Agent Registry |
| 7 | Version upgrade demo and dashboard |
| 8 | Final measurement, demo video, presentation |

If time runs short, keep the audit, write, guard, judge and eval loop, and reduce the dashboard first.

## Five-minute demo

1. Show a weak page and a question where the site is not cited.
2. Run the agents and open the trace in Langfuse.
3. Plant a hidden malicious instruction on a page and show the guard catching it.
4. Approve a good draft.
5. Show the version comparison and the experiment results.

## Questions for your feedback

- What did you mean by upgrading agents: versioning, or moving to a newer framework?
- Which would you want to see go deeper: evals, guardrails or A2A?
- What would make this useful in a real company?
