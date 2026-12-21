/** GET /api/catalog and GET /api/catalog/graph (backend/app/api/routes/learning.py). */

/** "ai": the review status of an AI-created role or technology; null for authored ones. */
export type AiLabel = string | null;

export type CatalogRole = {
  id: string; name: string; description: string;
  /** technology id -> required level (1-3) */
  technologies: Record<string, number>;
  ai: AiLabel;
};

export type CatalogTechnology = {
  id: string; name: string; category: string; // "" when not set
  /** true when the technology has a language the code runner can execute */
  practical_verification: boolean;
  ai: AiLabel;
};

export type CatalogConcept = { id: string; name: string; technology_id: string; difficulty: number; est_hours: number };

export type Catalog = { roles: CatalogRole[]; technologies: CatalogTechnology[]; concepts: CatalogConcept[] };

/** knowledge_graph.to_json: node ids are "tech:<id>", "concept:<id>" or "role:<id>". */
export type GraphNode = {
  id: string; kind: "tech" | "concept" | "role"; name: string;
  category?: string; tech?: string; difficulty?: number; hours?: number;
};
export type GraphEdge = { source: string; target: string; kind: string };
export type CatalogGraph = { nodes: GraphNode[]; edges: GraphEdge[] };
