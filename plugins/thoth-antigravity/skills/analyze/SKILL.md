---
name: analyze
description: Analyse un flux livré de Thoth contre sa traduction-référence, le Word que le traducteur de l'agence a validé après la livraison, et enregistre le rapport sur la page du flux ; intègre ensuite ce rapport à la mémoire et au guide de style, seulement à la demande du traducteur expert.
argument-hint: "<flowId> [fichier.docx]"
---

Appelle l'outil `thoth_read_procedure` avec `name` : `analyze`, puis suis le texte qu'il rend, avec ces arguments : `$ARGUMENTS`

Si cet outil manque, Thoth n'est pas connecté : affiche « Thoth n'est pas connecté : ajoutez le serveur MCP avec agy mcp add thoth <adresse>/mcp, connectez-vous par OAuth au premier appel, puis relancez la commande. » et arrête-toi. S'il refuse ou ne répond pas, affiche son code et son message, et arrête-toi.

Si ce texte n'est plus dans ton contexte, rappelle l'outil avant de continuer.
