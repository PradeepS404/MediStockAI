-- MediStock AI: Row Level Security (RLS) Policies
-- Enforces ADMIN, FACILITY_MANAGER, and PROCUREMENT_OFFICER access at the PostgreSQL layer.

ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE facilities ENABLE ROW LEVEL SECURITY;
ALTER TABLE medicines ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory ENABLE ROW LEVEL SECURITY;
ALTER TABLE medicine_batches ENABLE ROW LEVEL SECURITY;
ALTER TABLE inventory_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE consumption_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE suppliers ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE purchase_order_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE stock_transfers ENABLE ROW LEVEL SECURITY;
ALTER TABLE stock_transfer_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE predictions ENABLE ROW LEVEL SECURITY;
ALTER TABLE alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE notifications ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Helper functions reading the current authenticated profile
CREATE OR REPLACE FUNCTION current_user_role()
RETURNS TEXT AS $$
    SELECT role FROM profiles WHERE auth_user_id = auth.uid() AND status = 'active' LIMIT 1;
$$ LANGUAGE sql STABLE SECURITY DEFINER;

CREATE OR REPLACE FUNCTION current_user_facility_id()
RETURNS UUID AS $$
    SELECT assigned_facility_id FROM profiles WHERE auth_user_id = auth.uid() AND status = 'active' LIMIT 1;
$$ LANGUAGE sql STABLE SECURITY DEFINER;

-- Profiles: users read own profile; ADMIN manages all profiles
CREATE POLICY "profiles_read_own_or_admin" ON profiles
    FOR SELECT USING (auth_user_id = auth.uid() OR current_user_role() = 'ADMIN');
CREATE POLICY "profiles_admin_all" ON profiles
    FOR ALL USING (current_user_role() = 'ADMIN');

-- Facilities & Medicines & Suppliers: readable by all authenticated active users, writable by ADMIN
CREATE POLICY "facilities_read_all" ON facilities
    FOR SELECT USING (current_user_role() IS NOT NULL);
CREATE POLICY "facilities_admin_write" ON facilities
    FOR ALL USING (current_user_role() = 'ADMIN');

CREATE POLICY "medicines_read_all" ON medicines
    FOR SELECT USING (current_user_role() IS NOT NULL);
CREATE POLICY "medicines_admin_write" ON medicines
    FOR ALL USING (current_user_role() = 'ADMIN');

CREATE POLICY "suppliers_read_all" ON suppliers
    FOR SELECT USING (current_user_role() IS NOT NULL);
CREATE POLICY "suppliers_admin_or_po_write" ON suppliers
    FOR ALL USING (current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER'));

-- Inventory, Batches, Consumption, Transactions:
-- ADMIN & PROCUREMENT_OFFICER can read all; FACILITY_MANAGER can read/write their assigned facility (and read all for network visibility if needed, restricted write to assigned facility).
CREATE POLICY "inventory_read_role" ON inventory
    FOR SELECT USING (
        current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );
CREATE POLICY "inventory_write_role" ON inventory
    FOR ALL USING (
        current_user_role() = 'ADMIN'
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );

CREATE POLICY "batches_read_role" ON medicine_batches
    FOR SELECT USING (
        current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );
CREATE POLICY "batches_write_role" ON medicine_batches
    FOR ALL USING (
        current_user_role() = 'ADMIN'
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );

CREATE POLICY "consumption_read_role" ON consumption_records
    FOR SELECT USING (
        current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );
CREATE POLICY "consumption_insert_role" ON consumption_records
    FOR INSERT WITH CHECK (
        current_user_role() = 'ADMIN'
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );

CREATE POLICY "transactions_read_role" ON inventory_transactions
    FOR SELECT USING (
        current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );
CREATE POLICY "transactions_insert_role" ON inventory_transactions
    FOR INSERT WITH CHECK (
        current_user_role() = 'ADMIN'
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );

-- Stock Transfers: ADMIN sees and manages all; FACILITY_MANAGER sees/creates transfers involving their facility
CREATE POLICY "transfers_read_role" ON stock_transfers
    FOR SELECT USING (
        current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
        OR (current_user_role() = 'FACILITY_MANAGER' AND (source_facility_id = current_user_facility_id() OR destination_facility_id = current_user_facility_id()))
    );
CREATE POLICY "transfers_insert_role" ON stock_transfers
    FOR INSERT WITH CHECK (
        current_user_role() = 'ADMIN'
        OR (current_user_role() = 'FACILITY_MANAGER' AND (source_facility_id = current_user_facility_id() OR destination_facility_id = current_user_facility_id()))
    );
CREATE POLICY "transfers_update_admin" ON stock_transfers
    FOR UPDATE USING (current_user_role() = 'ADMIN');

CREATE POLICY "transfer_items_read_role" ON stock_transfer_items
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM stock_transfers st
            WHERE st.id = stock_transfer_id
              AND (
                  current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
                  OR (current_user_role() = 'FACILITY_MANAGER' AND (st.source_facility_id = current_user_facility_id() OR st.destination_facility_id = current_user_facility_id()))
              )
        )
    );
CREATE POLICY "transfer_items_write_role" ON stock_transfer_items
    FOR ALL USING (
        EXISTS (
            SELECT 1 FROM stock_transfers st
            WHERE st.id = stock_transfer_id
              AND (
                  current_user_role() = 'ADMIN'
                  OR (current_user_role() = 'FACILITY_MANAGER' AND (st.source_facility_id = current_user_facility_id() OR st.destination_facility_id = current_user_facility_id()))
              )
        )
    );

-- Purchase Orders: ADMIN and PROCUREMENT_OFFICER manage all; FACILITY_MANAGER reads own facility POs
CREATE POLICY "po_read_role" ON purchase_orders
    FOR SELECT USING (
        current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );
CREATE POLICY "po_write_role" ON purchase_orders
    FOR ALL USING (current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER'));

CREATE POLICY "po_items_read_role" ON purchase_order_items
    FOR SELECT USING (
        EXISTS (
            SELECT 1 FROM purchase_orders po
            WHERE po.id = purchase_order_id
              AND (
                  current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
                  OR (current_user_role() = 'FACILITY_MANAGER' AND po.facility_id = current_user_facility_id())
              )
        )
    );
CREATE POLICY "po_items_write_role" ON purchase_order_items
    FOR ALL USING (current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER'));

-- Predictions, Alerts, Notifications
CREATE POLICY "predictions_read_role" ON predictions
    FOR SELECT USING (
        current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
    );

CREATE POLICY "alerts_read_role" ON alerts
    FOR SELECT USING (
        current_user_role() IN ('ADMIN', 'PROCUREMENT_OFFICER')
        OR (current_user_role() = 'FACILITY_MANAGER' AND (facility_id IS NULL OR facility_id = current_user_facility_id()))
    );

CREATE POLICY "notifications_read_role" ON notifications
    FOR SELECT USING (
        current_user_role() = 'ADMIN'
        OR recipient_profile_id = (SELECT id FROM profiles WHERE auth_user_id = auth.uid() LIMIT 1)
        OR (current_user_role() = 'FACILITY_MANAGER' AND facility_id = current_user_facility_id())
        OR (current_user_role() = 'PROCUREMENT_OFFICER' AND category IN ('PROCUREMENT', 'STOCKOUT'))
    );

-- Audit logs: ADMIN only
CREATE POLICY "audit_admin_read" ON audit_logs
    FOR SELECT USING (current_user_role() = 'ADMIN');

