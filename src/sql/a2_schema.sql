-- A2 explicit-meaning model: identity kinds, contextual roles, term mappings,
-- allowed relation types, policy versions/rules and typed fact tables.

CREATE TABLE run_context (
  as_of TEXT NOT NULL,
  policy_id TEXT NOT NULL,
  viewer_id TEXT NOT NULL,
  order_id TEXT NOT NULL
);

CREATE TABLE identity_kind (
  kind_id TEXT PRIMARY KEY,
  description TEXT NOT NULL
);

CREATE TABLE relation_type (
  predicate TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  domain_kind TEXT NOT NULL REFERENCES identity_kind(kind_id),
  range_kind TEXT NOT NULL REFERENCES identity_kind(kind_id),
  material INTEGER NOT NULL CHECK (material IN (0,1)),
  direction_text TEXT NOT NULL
);

CREATE TABLE role_type (
  role_id TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  identity_kind TEXT NOT NULL REFERENCES identity_kind(kind_id)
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

CREATE TABLE identity (
  identity_id TEXT PRIMARY KEY,
  kind_id TEXT NOT NULL REFERENCES identity_kind(kind_id),
  label TEXT NOT NULL,
  country TEXT
);

CREATE TABLE term_mapping (
  mapping_id TEXT PRIMARY KEY,
  stated_value TEXT NOT NULL,
  target_kind TEXT NOT NULL REFERENCES identity_kind(kind_id),
  target_id TEXT NOT NULL REFERENCES identity(identity_id),
  origin_source TEXT NOT NULL,
  note TEXT,
  UNIQUE (stated_value, target_kind)
);

CREATE TABLE role_binding (
  binding_id TEXT PRIMARY KEY,
  source_record_id TEXT NOT NULL REFERENCES source_record(record_id),
  role_id TEXT NOT NULL REFERENCES role_type(role_id),
  stated_value TEXT,
  identity_id TEXT REFERENCES identity(identity_id),
  mapping_id TEXT REFERENCES term_mapping(mapping_id)
);

CREATE TABLE route (
  route_id TEXT PRIMARY KEY,
  alias TEXT NOT NULL UNIQUE,
  component_part_id TEXT NOT NULL REFERENCES identity(identity_id),
  candidate_site_id TEXT NOT NULL REFERENCES identity(identity_id),
  destination_plant_id TEXT NOT NULL REFERENCES identity(identity_id),
  order_id TEXT NOT NULL REFERENCES identity(identity_id),
  source_record_id TEXT
);

CREATE TABLE order_fact (
  order_id TEXT PRIMARY KEY REFERENCES identity(identity_id),
  customer_entity_id TEXT NOT NULL REFERENCES identity(identity_id),
  plant_id TEXT NOT NULL REFERENCES identity(identity_id),
  product_part_id TEXT NOT NULL REFERENCES identity(identity_id),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  unit TEXT,
  due_date TEXT NOT NULL
);

CREATE TABLE order_requirement (
  order_id TEXT NOT NULL REFERENCES identity(identity_id),
  component_part_id TEXT NOT NULL REFERENCES identity(identity_id),
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  unit TEXT NOT NULL,
  PRIMARY KEY (order_id, component_part_id)
);

CREATE TABLE relation_fact (
  fact_id TEXT PRIMARY KEY,
  subject_id TEXT NOT NULL REFERENCES identity(identity_id),
  predicate TEXT NOT NULL REFERENCES relation_type(predicate),
  object_id TEXT NOT NULL REFERENCES identity(identity_id),
  route_id TEXT REFERENCES route(route_id),
  valid_from TEXT NOT NULL,
  valid_to TEXT NOT NULL,
  source_record_id TEXT,
  CHECK (valid_from < valid_to)
);

CREATE TABLE approval_assertion (
  approval_id TEXT PRIMARY KEY,
  route_id TEXT NOT NULL REFERENCES route(route_id),
  site_id TEXT NOT NULL REFERENCES identity(identity_id),
  part_id TEXT NOT NULL REFERENCES identity(identity_id),
  plant_id TEXT NOT NULL REFERENCES identity(identity_id),
  authority TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('approval','denial')),
  valid_from TEXT,
  valid_to TEXT,
  source_record_id TEXT
);

CREATE TABLE document (
  document_id TEXT PRIMARY KEY,
  approval_id TEXT NOT NULL REFERENCES approval_assertion(approval_id),
  document_type TEXT NOT NULL,
  issued_date TEXT NOT NULL,
  locator TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE capacity_commitment (
  commitment_id TEXT PRIMARY KEY,
  route_id TEXT NOT NULL UNIQUE REFERENCES route(route_id),
  site_id TEXT NOT NULL REFERENCES identity(identity_id),
  confirmed_units INTEGER NOT NULL CHECK (confirmed_units >= 0),
  unit TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE delivery_promise (
  promise_id TEXT PRIMARY KEY,
  route_id TEXT NOT NULL UNIQUE REFERENCES route(route_id),
  site_id TEXT NOT NULL REFERENCES identity(identity_id),
  promised_date TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE site_availability (
  site_id TEXT PRIMARY KEY REFERENCES identity(identity_id),
  available INTEGER NOT NULL CHECK (available IN (0,1)),
  observed_date TEXT NOT NULL,
  source_record_id TEXT
);

CREATE TABLE disruption (
  disruption_id TEXT PRIMARY KEY,
  site_id TEXT NOT NULL REFERENCES identity(identity_id),
  kind TEXT NOT NULL,
  valid_from TEXT NOT NULL,
  valid_to TEXT NOT NULL,
  description TEXT NOT NULL,
  source_record_id TEXT,
  CHECK (valid_from < valid_to)
);

CREATE TABLE policy_version (
  policy_id TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  description TEXT NOT NULL
);

CREATE TABLE policy_rule (
  policy_id TEXT NOT NULL REFERENCES policy_version(policy_id),
  rule_key TEXT NOT NULL,
  value INTEGER NOT NULL,
  description TEXT NOT NULL,
  PRIMARY KEY (policy_id, rule_key)
);

CREATE TABLE rule_definition (
  rule_id TEXT PRIMARY KEY,
  condition_key TEXT NOT NULL,
  description TEXT NOT NULL,
  operator_text TEXT NOT NULL
);

CREATE TABLE register_statement (
  register_id TEXT PRIMARY KEY,
  part_id TEXT NOT NULL REFERENCES identity(identity_id),
  plant_id TEXT NOT NULL REFERENCES identity(identity_id),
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
  site_id TEXT NOT NULL REFERENCES identity(identity_id),
  PRIMARY KEY (register_id, route_id)
);

CREATE TABLE viewer (
  viewer_id TEXT PRIMARY KEY,
  label TEXT NOT NULL
);

CREATE TABLE viewer_access (
  viewer_id TEXT NOT NULL REFERENCES viewer(viewer_id),
  order_id TEXT NOT NULL REFERENCES identity(identity_id),
  access TEXT NOT NULL CHECK (access IN ('allow','denied')),
  PRIMARY KEY (viewer_id, order_id)
);

CREATE TABLE site_feed (
  feed_id TEXT PRIMARY KEY,
  supplier_stated TEXT NOT NULL,
  observed_date TEXT NOT NULL,
  source_record_id TEXT
);

CREATE INDEX idx_a2_relation_subject ON relation_fact(subject_id);
CREATE INDEX idx_a2_relation_predicate ON relation_fact(predicate);
CREATE INDEX idx_a2_assertion_route ON approval_assertion(route_id);
CREATE INDEX idx_a2_document_approval ON document(approval_id);

CREATE TRIGGER trg_relation_fact_insert
BEFORE INSERT ON relation_fact
FOR EACH ROW
WHEN (SELECT kind_id FROM identity WHERE identity_id = NEW.subject_id) IS NOT
       (SELECT domain_kind FROM relation_type WHERE predicate = NEW.predicate)
  OR (SELECT kind_id FROM identity WHERE identity_id = NEW.object_id) IS NOT
       (SELECT range_kind FROM relation_type WHERE predicate = NEW.predicate)
BEGIN
  SELECT RAISE(ABORT, 'relation domain/range violation');
END;

CREATE TRIGGER trg_relation_fact_update
BEFORE UPDATE ON relation_fact
FOR EACH ROW
WHEN (SELECT kind_id FROM identity WHERE identity_id = NEW.subject_id) IS NOT
       (SELECT domain_kind FROM relation_type WHERE predicate = NEW.predicate)
  OR (SELECT kind_id FROM identity WHERE identity_id = NEW.object_id) IS NOT
       (SELECT range_kind FROM relation_type WHERE predicate = NEW.predicate)
BEGIN
  SELECT RAISE(ABORT, 'relation domain/range violation');
END;
