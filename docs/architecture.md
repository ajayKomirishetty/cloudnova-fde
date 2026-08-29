# Architecture

```mermaid
flowchart TD

    A[cloudnova_invoices.csv]
        --> B[Python Cleaning Pipeline]

    B --> B1[Normalize Categories]
    B --> B2[Parse Dates]
    B --> B3[Parse Amounts + FX]
    B --> B4[Normalize Booleans + Email]
    B --> B5[Deduplicate + Conflict Audit]

    B1 --> C[Clean invoices_clean]
    B2 --> C
    B3 --> C
    B4 --> C
    B5 --> C

    C --> D[(DuckDB)]

    Q[Stakeholder Question]
        --> E[LLM NL → SQL]

    D --> E

    E --> F[SQL Safety Validator]

    F --> D

    D --> G[Query Result]

    G --> H[Answer + SQL + Provenance]