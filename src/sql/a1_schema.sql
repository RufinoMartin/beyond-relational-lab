-- A1 conventional relational model: normalised tables, keys, checks and indexes.

CREATE TABLE run_context (
  as_of TEXT NOT NULL,
  policy_id TEXT NOT NULL,
  viewer_id TEXT NOT NULL,
  order_id TEXT NOT NULL
);

CREATE TABLE legal_entity (
  entity_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  country TEXT NOT NULL
);

CREATE TABLE site (
  site_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  country TEXT NOT NULL,
  operator_entity_id TEXT NOT NULL REFERENCES legal_entity(entity_id),
  source_record_id TEXT
);

CREATE TABLE site_alias (
  alias_code TEXT PRIMARY KEY,
  site_id TEXT NOT NULL REFERENCES site(site_id),
  source_system TEXT NOT NULL,
  note TEXT,
  source_record_id TEXT
);

CREATE TABLE ownership (
  parent_entity_id TEXT NOT NULL REFERENCES legal_entity(entity_id),
  child_entity_id TEXT NOT NULL REFERENCES legal_entity(entity_id),
  relation TEXT NOT NULL,
  valid_from TEXT NOT NULL,
  valid_to TEXT NOT NULL,
  source_record_id TEXT,
  PRIMARY KEY (parent_entity_id, child_entity_id),
  CHECK (parent_entity_id <> child_entity_id),
  CHECK (valid_from < valid_to)
);

CREATE TABLE part (
  part_id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  unit TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE "order" (
  order_id TEXT PRIMARY KEY,
  customer_entity_id TEXT NOT NULL REFERENCES legal_entity(entity_id),
  plant_id TEXT NOT NULL REFERENCES site(site_id),
  product_part_id TEXT NOT NULL REFERENCES part(part_id),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  due_date TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE order_requirement (
  order_id TEXT NOT NULL REFERENCES "order"(order_id),
  component_part_id TEXT NOT NULL REFERENCES part(part_id),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  unit TEXT NOT NULL,
  source_record_id TEXT,
  PRIMARY KEY (order_id, component_part_id)
);

CREATE TABLE route (
  route_id TEXT PRIMARY KEY,
  alias TEXT NOT NULL UNIQUE,
  component_part_id TEXT NOT NULL REFERENCES part(part_id),
  candidate_site_id TEXT NOT NULL REFERENCES site(site_id),
  destination_plant_id TEXT NOT NULL REFERENCES site(site_id),
  order_id TEXT NOT NULL REFERENCES "order"(order_id),
  source_record_id TEXT
);

CREATE TABLE dependency_edge (
  edge_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL,
  predicate TEXT NOT NULL CHECK (predicate IN ('produces','consumed_at','manufactures','required_at','assembles','owns','operates')),
  object_id TEXT NOT NULL,
  route_id TEXT REFERENCES route(route_id),
  valid_from TEXT NOT NULL,
  valid_to TEXT NOT NULL,
  source_record_id TEXT,
  CHECK (valid_from < valid_to)
);

CREATE TABLE approval (
  approval_id TEXT PRIMARY KEY,
  route_id TEXT NOT NULL REFERENCES route(route_id),
  site_id TEXT NOT NULL REFERENCES site(site_id),
  part_id TEXT NOT NULL REFERENCES part(part_id),
  plant_id TEXT NOT NULL REFERENCES site(site_id),
  authority TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('approval','denial')),
  valid_from TEXT,
  valid_to TEXT,
  source_record_id TEXT
);

CREATE TABLE approval_document (
  document_id TEXT PRIMARY KEY,
  approval_id TEXT NOT NULL REFERENCES approval(approval_id),
  document_type TEXT NOT NULL,
  issued_date TEXT NOT NULL,
  locator TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE capacity_commitment (
  commitment_id TEXT PRIMARY KEY,
  route_id TEXT NOT NULL UNIQUE REFERENCES route(route_id),
  site_id TEXT NOT NULL REFERENCES site(site_id),
  confirmed_units INTEGER NOT NULL CHECK (confirmed_units >= 0),
  unit TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE delivery_promise (
  promise_id TEXT PRIMARY KEY,
  route_id TEXT NOT NULL UNIQUE REFERENCES route(route_id),
  site_id TEXT NOT NULL REFERENCES site(site_id),
  promised_date TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE site_availability (
  site_id TEXT PRIMARY KEY REFERENCES site(site_id),
  available INTEGER NOT NULL CHECK (available IN (0,1)),
  observed_date TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE disruption (
  disruption_id TEXT PRIMARY KEY,
  site_id TEXT NOT NULL REFERENCES site(site_id),
  kind TEXT NOT NULL,
  valid_from TEXT NOT NULL,
  valid_to TEXT NOT NULL,
  description TEXT NOT NULL,
  source_record_id TEXT,
  CHECK (valid_from < valid_to)
);

CREATE TABLE policy (
  policy_id TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  description TEXT,
  window_start_inclusive INTEGER NOT NULL CHECK (window_start_inclusive IN (0,1)),
  window_end_exclusive INTEGER NOT NULL CHECK (window_end_exclusive IN (0,1)),
  require_through_delivery INTEGER NOT NULL CHECK (require_through_delivery IN (0,1))
);

CREATE TABLE register_statement (
  register_id TEXT PRIMARY KEY,
  part_id TEXT NOT NULL REFERENCES part(part_id),
  plant_id TEXT NOT NULL REFERENCES site(site_id),
  viewer_id TEXT NOT NULL,
  complete INTEGER NOT NULL CHECK (complete IN (0,1)),
  valid_from TEXT NOT NULL,
  valid_to TEXT NOT NULL,
  source_record_id TEXT,
  CHECK (valid_from < valid_to)
);

CREATE TABLE register_candidate (
  register_id TEXT NOT NULL REFERENCES register_statement(register_id),
  route_id TEXT NOT NULL REFERENCES route(route_id),
  site_id TEXT NOT NULL REFERENCES site(site_id),
  PRIMARY KEY (register_id, route_id)
);

CREATE TABLE viewer (
  viewer_id TEXT PRIMARY KEY,
  label TEXT NOT NULL
);

CREATE TABLE viewer_access (
  viewer_id TEXT NOT NULL REFERENCES viewer(viewer_id),
  order_id TEXT NOT NULL REFERENCES "order"(order_id),
  access TEXT NOT NULL CHECK (access IN ('allow','denied')),
  PRIMARY KEY (viewer_id, order_id)
);

CREATE TABLE source_record (
  record_id TEXT PRIMARY KEY,
  source_system TEXT NOT NULL,
  record_type TEXT NOT NULL,
  asserted_value TEXT,
  observed_date TEXT,
  locator TEXT,
  note TEXT
);

CREATE TABLE site_feed (
  feed_id TEXT PRIMARY KEY,
  supplier_stated TEXT NOT NULL,
  observed_date TEXT NOT NULL,
  source_record_id TEXT
);

CREATE INDEX idx_edge_subject ON dependency_edge(subject_id);
CREATE INDEX idx_edge_object ON dependency_edge(object_id);
CREATE INDEX idx_approval_route ON approval(route_id);
CREATE INDEX idx_document_approval ON approval_document(approval_id);
CREATE INDEX idx_register_candidate_register ON register_candidate(register_id);

CREATE VIEW v_site_feed_resolved AS
SELECT f.feed_id,
       f.supplier_stated,
       f.observed_date,
       f.source_record_id,
       a.site_id AS resolved_site_id,
       a.alias_code AS matched_alias_code
FROM site_feed f
LEFT JOIN site_alias a ON a.alias_code = f.supplier_stated;
