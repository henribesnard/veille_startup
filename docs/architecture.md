# Architecture multi-agents

Schéma des agents et des handoffs (niveaux 0 à 4) :

```mermaid
flowchart TD
    SCHED["Planificateur APScheduler<br/>quotidien 7h / hebdo lundi 8h / mensuel 1er 9h"] --> ORCH
    subgraph N0["Niveau 0 — Pilotage"]
        ORCH["Orchestrateur (mistral-large-4)<br/>budget, erreurs, relances, journal des décisions"]
    end
    subgraph N1["Niveau 1 — Veille (parallèle)"]
        V1["Veilleur Besoins & Douleurs (small-4)"]
        V2["Veilleur Startups & Marché (small-4)"]
        V3["Veilleur Recherche & Frontières (large-4)"]
        V4["Veilleur Tech & Open source (small-4)"]
        V5["Veilleur Financements publics (small-4)"]
        V6["Veilleur Réglementation (small-4)"]
        V7["Veilleur Société & Données (small-4)"]
    end
    DB[("PostgreSQL + pgvector / SQLite<br/>signaux, themes, idees+embedding,<br/>evaluations, verdicts, dossiers,<br/>decisions_comite, couts_cycle")]
    subgraph N2["Niveau 2 — Analyse"]
        AGG["Agrégateur de motifs (large-4)"]
        GEN["Générateur d'idées (large-4)"]
        DED["Dédoublonneur (mistral-embed + pgvector)"]
    end
    subgraph N3["Niveau 3 — Validation (indépendants)"]
        A1["Analyste Marché FR"]; A2["Analyste Concurrence"]; A3["Analyste Réglementaire"]
        A4["Analyste Technique"]; A5["Analyste Financement"]
        DIA["Avocat du diable"]; COM["Comité de notation<br/>score pondéré calculé en code"]
    end
    subgraph N4["Niveau 4 — Production"]
        RED["Rédacteur de dossiers (large-4)"]
        VER["Vérificateur fact-check<br/>boucle max 2 + détecteur déterministe"]
        EDT["Éditeur du rapport hebdo"]
    end
    ORCH --> V1 & V2 & V3 & V4 & V5 & V6 & V7
    V1 & V2 & V3 & V4 & V5 & V6 & V7 --> DB
    ORCH --> AGG --> GEN --> DED --> DB
    DED --> A1 & A2 & A3 & A4 & A5
    A1 & A2 & A3 & A4 & A5 --> DIA --> COM
    COM -->|"rejetée"| DB
    COM -->|"à surveiller"| DB
    COM -->|"retenue"| RED --> VER -->|OK| EDT --> OUT["Livrables : dossiers .md + CSV + rapport hebdo"]
    VER -->|corrections| RED
```

## Handoffs
Dans le SDK Agents actuel (`mistralai-agents`), un handoff = un **subagent** qui rend la
main au parent. Dans ce projet, les transferts entre niveaux sont pilotés en code par
l'Orchestrateur (fan-out parallèle des veilleurs et des analystes), chaque appel agent
étant journalisé dans `decisions_comite` / `couts_cycle` (traçabilité).

## Connecteurs
- `web_search` / `web_search_premium` (AFP/AP) : veilleurs startups & actu, analystes, vérificateur.
- `code_interpreter` : analyste marché (TAM/SAM/SOM), comité (score pondéré).
- `document_library` (RAG) : agrégateur, rédacteur, éditeur sur les rapports passés.
- MCP personnalisés (`veille/tools/mcp/`) : HN, arXiv/OpenAlex/S2/HAL, GitHub/ProductHunt/RSS, data publics (INSEE, data.gouv, EUR-Lex, Légifrance/JORF, CORDIS, TED).

## Modèles (vérifiés docs.mistral.ai)
| Rôle | Modèle |
|---|---|
| Analyse, synthèse, critique, rédaction | `mistral-large-4` |
| Raisonnement transparent | `magistral-medium` |
| Tri de masse, classification | `mistral-small-4` |
| Code | `codestral` |
| Embeddings (dédup) | `mistral-embed` |
