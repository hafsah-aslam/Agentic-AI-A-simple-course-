-- Referential constraints of TPC-C. The specification declares them without referential actions; here every child
-- key is ON DELETE CASCADE along the natural ownership hierarchy (warehouse > district > customer > orders >
-- order_line, plus history, new_order, stock). order_line is reachable by two paths (via orders and via stock/item).
ALTER TABLE district   ADD FOREIGN KEY (d_w_id) REFERENCES warehouse(w_id) ON DELETE CASCADE;
ALTER TABLE customer   ADD FOREIGN KEY (c_w_id, c_d_id) REFERENCES district(d_w_id, d_id) ON DELETE CASCADE;
ALTER TABLE history    ADD FOREIGN KEY (h_c_w_id, h_c_d_id, h_c_id) REFERENCES customer(c_w_id, c_d_id, c_id) ON DELETE CASCADE;
ALTER TABLE history    ADD FOREIGN KEY (h_w_id, h_d_id) REFERENCES district(d_w_id, d_id) ON DELETE CASCADE;
ALTER TABLE orders     ADD FOREIGN KEY (o_w_id, o_d_id, o_c_id) REFERENCES customer(c_w_id, c_d_id, c_id) ON DELETE CASCADE;
ALTER TABLE new_order  ADD FOREIGN KEY (no_w_id, no_d_id, no_o_id) REFERENCES orders(o_w_id, o_d_id, o_id) ON DELETE CASCADE;
ALTER TABLE order_line ADD FOREIGN KEY (ol_w_id, ol_d_id, ol_o_id) REFERENCES orders(o_w_id, o_d_id, o_id) ON DELETE CASCADE;
ALTER TABLE order_line ADD FOREIGN KEY (ol_supply_w_id, ol_i_id) REFERENCES stock(s_w_id, s_i_id) ON DELETE CASCADE;
ALTER TABLE stock      ADD FOREIGN KEY (s_w_id) REFERENCES warehouse(w_id) ON DELETE CASCADE;
ALTER TABLE stock      ADD FOREIGN KEY (s_i_id) REFERENCES item(i_id) ON DELETE CASCADE;
-- indexes: the standard TPC-C secondary indexes plus the child-key indexes the cascades need
CREATE INDEX customer_name_idx ON customer (c_w_id, c_d_id, c_last, c_first);
CREATE INDEX orders_cust_idx   ON orders (o_w_id, o_d_id, o_c_id, o_id);
CREATE INDEX history_cust_idx  ON history (h_c_w_id, h_c_d_id, h_c_id);
CREATE INDEX history_dist_idx  ON history (h_w_id, h_d_id);
CREATE INDEX ol_stock_idx      ON order_line (ol_supply_w_id, ol_i_id);
CREATE INDEX stock_item_idx    ON stock (s_i_id);
