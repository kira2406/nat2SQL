CREATE TABLE organizations (id text PRIMARY KEY, name text NOT NULL);
CREATE TABLE users (id text PRIMARY KEY, tenant_id text NOT NULL REFERENCES organizations(id), email text NOT NULL, phone text, created_at timestamptz NOT NULL DEFAULT now());
CREATE TABLE orders (id text PRIMARY KEY, tenant_id text NOT NULL REFERENCES organizations(id), created_at timestamptz NOT NULL, amount numeric(12,2) NOT NULL, status text NOT NULL);
CREATE TABLE invoices (id text PRIMARY KEY, tenant_id text NOT NULL REFERENCES organizations(id), issued_at timestamptz NOT NULL, amount numeric(12,2) NOT NULL, status text NOT NULL);
CREATE TABLE audit_logs (id text PRIMARY KEY, tenant_id text NOT NULL REFERENCES organizations(id), user_id text REFERENCES users(id), created_at timestamptz NOT NULL, action text NOT NULL);
CREATE ROLE analytics_reader NOLOGIN;
GRANT analytics_reader TO analytics_app;
GRANT SELECT ON organizations, users, orders, invoices, audit_logs TO analytics_reader;
CREATE INDEX orders_tenant_created_idx ON orders(tenant_id, created_at);
CREATE INDEX invoices_tenant_issued_idx ON invoices(tenant_id, issued_at);

INSERT INTO organizations VALUES ('org_a', 'Northwind Analytics'), ('org_b', 'Contoso Services');
INSERT INTO users VALUES
 ('u_a1','org_a','alex.morgan@northwind.example','+1-212-555-0134','2025-01-05T12:00:00Z'),
 ('u_a2','org_a','sam.lee@northwind.example','+1-212-555-0178','2025-02-09T12:00:00Z'),
 ('u_b1','org_b','jordan.chen@contoso.example','+1-415-555-0199','2025-01-12T12:00:00Z');
INSERT INTO orders VALUES
 ('o_a1','org_a','2025-01-05T10:00:00Z',125.50,'paid'), ('o_a2','org_a','2025-01-07T10:00:00Z',80.00,'pending'),
 ('o_a3','org_a','2025-02-03T10:00:00Z',300.00,'paid'), ('o_b1','org_b','2025-01-05T10:00:00Z',999.00,'paid');
INSERT INTO invoices VALUES
 ('i_a1','org_a','2025-01-10T10:00:00Z',205.50,'paid'), ('i_a2','org_a','2025-02-10T10:00:00Z',300.00,'open'),
 ('i_b1','org_b','2025-01-10T10:00:00Z',9000.00,'paid');
INSERT INTO audit_logs VALUES
 ('a_a1','org_a','u_a1','2025-01-05T12:30:00Z','login'), ('a_b1','org_b','u_b1','2025-01-12T12:30:00Z','login');

ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;
CREATE POLICY users_tenant_policy ON users USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
CREATE POLICY orders_tenant_policy ON orders USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
CREATE POLICY invoices_tenant_policy ON invoices USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
CREATE POLICY audits_tenant_policy ON audit_logs USING (tenant_id = current_setting('app.tenant_id', true)) WITH CHECK (tenant_id = current_setting('app.tenant_id', true));
