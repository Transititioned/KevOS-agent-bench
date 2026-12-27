# KevOS Agent Runner

This repo now has a basic programmatic agent runner.

The first goal is simple:

> Given a run folder and an agent name, read the relevant inputs and generate the next output file.

## Setup

From the repo root:

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
cp .env.example .env
```

## Truffle Hound micro missions

In the web app, select **Truffle Hound** under **Mission type**. Give it one question and paste the existing passage or a sentence describing what the chapter already says. Use the Truffle Hound fields for the discipline, place, original search languages, original publication years, and source types. Leave fields blank for a broader search. Use **Required settings** to tell the researcher to put sources that miss a chosen requirement in a separate leads note. Add local search terms or practitioner examples under **Additional Research Directions**. **Test Mode** shows the directions that would be sent. Results appear under **Research Dossier** and export as a short Markdown brief. Select **Standard** for a full dossier with separate review stages.

A first mission for the adoption chapter:

- **Research Topic / Question:** Find one documented case where a team kept part of an AI pilot and dropped another once ordinary work resumed. What made the difference?
- **Book Section Material:** We already cover task fit, training, review and ownership. Our fictional invoice team keeps record gathering and takes back the explanation. Find a small detail that sharpens this example, or a different workflow that exposes a useful exception.
- **Additional Research Directions:** Start with Japanese and French practitioner or public-sector write-ups. Try local terms for what changed after the trial, how work settled into a routine, and what a team stopped doing. Follow leads into original accounts.

The mode makes a single Responses request with at most eight built-in tool calls and a 5,000-token generation limit, including reasoning. It asks for zero to three additions, a short **Contrarian Perspectives** section (also shown in its own tab) and a **Perspective Map** of the roles, countries and languages searched, all within 600 words. Both research modes share the same two principles, `RESEARCH_PRINCIPLES` in `scripts/kevos_book_harness.py`. It displays the provider's search queries when available. A tool call can contain more than one query.
