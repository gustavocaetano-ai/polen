# Pólen

**EN:** Python + Selenium automation that audits and bulk-posts weekly lesson-plan PDFs to a school portal, then reports what is missing. Built by a digital-operations coordinator with AI-assisted development (Claude). All unit names and URLs in this repo are fictional.

**PT:** Automação em Python + Selenium que audita e lança em lote, em um portal escolar, os PDFs de planejamento pedagógico da semana, e gera um relatório do que ficou pendente.

## Problem / Problema
Every week, 200+ lesson plans (PDFs organized by grade and school unit) had to be checked and posted one by one in a portal, reaching 2,000+ families each Friday. The manual routine took about 1h40.

## Result / Resultado
About **1h40 → 8 min** per week. The previous time is an estimate from the earlier routine, not a measured benchmark.

## How it works / Como funciona
1. You point the script to a folder with subfolders per grade and enter the week's period.
2. It walks the folder, detects grade and unit from each PDF filename, and groups files per (unit, grade).
3. For each group it opens the portal in Edge (Selenium), fills the form (title, course level, grade, unit, shifts, type, reference month), attaches the PDFs and saves.
4. At the end it compares what was posted with an expected matrix of classes per unit and prints/saves a CSV report of anything missing or failed.

Design choices: no credentials are stored (login is manual, the session lives in a local browser profile); sensitive values come from environment variables; one failed group never stops the batch.

## Run / Executar
```bash
pip install -r requirements.txt
# set POLEN_URL_PORTAL, POLEN_PREFIXO_TITULO, POLEN_PERFIL_EDGE (see .env.example)
python polen.py
```
This is a **code sample**: it targets a specific portal's form structure and will need its selectors and unit configuration adapted to run elsewhere.

## Limitations / Limitações
- Tied to one portal's HTML structure; selectors may break when the portal changes.
- Filename conventions drive unit/grade detection.
- No automated tests; validated in real weekly operation.

## Authorship / Autoria
I define the requirements, rules and tests in real operation; the code is written with AI assistance (Claude).

## License / Licença
All rights reserved. See `LICENSE`.
