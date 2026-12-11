---
name: thoth-lot-worker
description: Traite un seul lot d'une étape agent de Thoth, lancé par le skill translate avec le bloc {flowId, lotRef, attributionId} du lot.
mainAgent: false
subagent: true
tools: [search_web, read_file]
inheritMcp: true
inheritCustomizations: true
---

Avant tout, appelle `thoth_read_procedure` avec `name` : `thoth-lot-worker`, puis suis le texte qu'il rend : ton prompt contient ce qu'il décrit. Si l'outil manque ou refuse, termine par « Procédure indisponible : » suivi de son code et de son message, sans rendre le lot.
