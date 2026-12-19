# One Postgres database for filters, vectors and the trait graph

Search combines hard filters, vector similarity and, later, relationships between players and traits. We use a single Postgres instance with pgvector, and will store the trait graph as relational tables. At a few thousand players, a dedicated vector or graph database would add a service to operate without a measurable benefit.

## Considered Options

- **Neo4j for the trait graph**: rejected for now; our expected graph queries are one or two hops deep, which SQL joins handle well.
- **A dedicated vector database**: rejected; filtering and similarity search belong in the same query.
