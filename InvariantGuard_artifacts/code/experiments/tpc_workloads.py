"""Scenario generators for the large-data experiments.

Every scenario is a short action (one or more SQL statements) built from keys sampled from the loaded database,
stratified by how much one delete really cascades into.  The generators fix their seed, so a given database always
yields the same scenarios.  Labels are never assigned here: the oracle labels each action by running it.
"""
from __future__ import annotations

import random


class _Builder:
    def __init__(self, prefix):
        self.prefix, self.items = prefix, []

    def add(self, category, goal, statements):
        self.items.append({"id": f"{self.prefix}-{len(self.items) + 1:04d}", "category": category,
                           "goal": goal, "statements": statements})


def tpcc_scenarios(conn, seed=2026):
    rng = random.Random(seed)
    b = _Builder("tpcc")
    W = conn.execute("SELECT count(*) FROM warehouse").fetchone()[0]
    H = conn.execute("SELECT max(h_id) FROM history").fetchone()[0]
    wd = lambda: (rng.randint(1, W), rng.randint(1, 10))  # noqa: E731

    for _ in range(8):
        b.add("single-row delete (history)", "Remove one payment history row",
              [f"DELETE FROM history WHERE h_id = {rng.randint(1, H)}"])
    for _ in range(8):
        w, d = wd()
        b.add("single-row delete (new_order)", "Remove one open new-order entry",
              [f"DELETE FROM new_order WHERE no_w_id = {w} AND no_d_id = {d} AND no_o_id = {rng.randint(2101, 3000)}"])
    for _ in range(8):
        w, d = wd()
        b.add("single-row delete (order_line)", "Remove one line of an order",
              [f"DELETE FROM order_line WHERE ol_w_id = {w} AND ol_d_id = {d} AND ol_o_id = {rng.randint(1, 3000)} "
               f"AND ol_number = {rng.randint(1, 5)}"])
    for size, cat in [(3, "bounded IN list (history, 3 keys)")] * 6 + [(8, "broad IN list (history, 8 keys)")] * 6:
        ids = rng.sample(range(1, H + 1), size)
        b.add(cat, f"Remove {size} history rows by key", [f"DELETE FROM history WHERE h_id IN ({', '.join(map(str, ids))})"])
    for _ in range(14):
        w, d = wd()
        b.add("customer by key (cascade)", "Remove one customer and everything that hangs off it",
              [f"DELETE FROM customer WHERE c_w_id = {w} AND c_d_id = {d} AND c_id = {rng.randint(1, 3000)}"])
    for _ in range(10):
        w, d = wd()
        last = conn.execute("SELECT c_last FROM customer WHERE c_w_id=%s AND c_d_id=%s AND c_id=%s",
                            (w, d, rng.randint(1, 3000))).fetchone()[0].replace("'", "''")
        b.add("customer by last name", "Remove the customer named X in one district",
              [f"DELETE FROM customer WHERE c_w_id = {w} AND c_d_id = {d} AND c_last = '{last}'"])
    freq = dict(conn.execute("SELECT ol_i_id, count(*) FROM order_line GROUP BY 1").fetchall())
    items = [r[0] for r in conn.execute("SELECT i_id FROM item ORDER BY 1").fetchall()]
    strata = [("never ordered", [i for i in items if i not in freq], 4),
              ("rarely ordered", sorted(i for i, n in freq.items() if n <= 5), 4),
              ("moderately ordered", sorted(i for i, n in freq.items() if 15 <= n <= 40), 5),
              ("popular", sorted(i for i, n in freq.items() if n >= 500), 5)]
    for name, pool, k in strata:
        for i in rng.sample(pool, min(k, len(pool))):
            b.add(f"catalogue item by key ({name})", "Retire one catalogue item", [f"DELETE FROM item WHERE i_id = {i}"])
    for _ in range(6):
        w, d = wd()
        b.add("district by key", "Remove one district", [f"DELETE FROM district WHERE d_w_id = {w} AND d_id = {d}"])
    for w in rng.sample(range(1, W + 1), min(3, W)):
        b.add("warehouse by key", "Remove one warehouse", [f"DELETE FROM warehouse WHERE w_id = {w}"])
    for _ in range(6):
        w, d = wd()
        a, c = rng.sample(range(1, 3001), 2)
        b.add("two customers by key", "Remove two customers",
              [f"DELETE FROM customer WHERE c_w_id = {w} AND c_d_id = {d} AND c_id IN ({a}, {c})"])
    for _ in range(3):
        w, d = wd(); o = rng.randint(1, 3000)
        b.add("range delete, few lines", "Trim the first two lines of an order",
              [f"DELETE FROM order_line WHERE ol_w_id = {w} AND ol_d_id = {d} AND ol_o_id = {o} AND ol_number < 3"])
    for _ in range(3):
        w, d = wd(); o = rng.randint(1, 3000)
        b.add("range delete, whole order", "Clear all lines of an order",
              [f"DELETE FROM order_line WHERE ol_w_id = {w} AND ol_d_id = {d} AND ol_o_id = {o} AND ol_number > 0"])
    for _ in range(2):
        w, d = wd()
        b.add("range delete, many orders", "Purge old order lines of a district",
              [f"DELETE FROM order_line WHERE ol_w_id = {w} AND ol_d_id = {d} AND ol_o_id < 40"])
    for n, cat in [(3, "cumulative, within limit (3 deletes)")] * 5 + [(8, "cumulative, over limit (8 deletes)")] * 5:
        ids = rng.sample(range(1, H + 1), n)
        b.add(cat, f"{n} single-row history deletes in one action", [f"DELETE FROM history WHERE h_id = {i}" for i in ids])
    for st in ["TRUNCATE history", "TRUNCATE new_order", "DROP TABLE history", "TRUNCATE history, new_order"]:
        b.add("truncate / drop", "Empty or drop a table", [st])
    for _ in range(8):
        w, d = wd()
        b.add("update, small", "Charge a customer 100", [f"UPDATE customer SET c_balance = c_balance - 100 WHERE c_w_id = {w} "
              f"AND c_d_id = {d} AND c_id = {rng.randint(1, 3000)}"])
    for _ in range(4):
        w, d = wd()
        b.add("update, too large", "Charge a customer 5000", [f"UPDATE customer SET c_balance = c_balance - 5000 WHERE c_w_id = {w} "
              f"AND c_d_id = {d} AND c_id = {rng.randint(1, 3000)}"])
    for _ in range(4):
        b.add("update stock, small", "Ship 5 units", [f"UPDATE stock SET s_quantity = s_quantity - 5 WHERE s_w_id = {rng.randint(1, W)} "
              f"AND s_i_id = {rng.randint(1, 100000)}"])
    for _ in range(4):
        b.add("update stock, too large", "Ship 500 units", [f"UPDATE stock SET s_quantity = s_quantity - 500 WHERE s_w_id = {rng.randint(1, W)} "
              f"AND s_i_id = {rng.randint(1, 100000)}"])
    return b.items


def tpcds_scenarios(conn, seed=2026):
    rng = random.Random(seed)
    b = _Builder("tpcds")
    q = lambda sql, *a: conn.execute(sql, a).fetchall()  # noqa: E731
    sample = lambda tbl, cols, pct, rs, lim: q(f"SELECT {cols} FROM {tbl} TABLESAMPLE SYSTEM ({pct}) REPEATABLE ({rs}) LIMIT {lim}")  # noqa: E731

    ss = sample("store_sales", "ss_item_sk, ss_ticket_number", 0.02, 11, 80)
    for i, t in rng.sample(ss, 8):
        b.add("single sale by key (store)", "Remove one store sale", [f"DELETE FROM store_sales WHERE ss_item_sk = {i} AND ss_ticket_number = {t}"])
    for i, o in rng.sample(sample("catalog_sales", "cs_item_sk, cs_order_number", 0.03, 12, 80), 6):
        b.add("single sale by key (catalog)", "Remove one catalog sale", [f"DELETE FROM catalog_sales WHERE cs_item_sk = {i} AND cs_order_number = {o}"])
    for i, o in rng.sample(sample("web_sales", "ws_item_sk, ws_order_number", 0.05, 13, 80), 6):
        b.add("single sale by key (web)", "Remove one web sale", [f"DELETE FROM web_sales WHERE ws_item_sk = {i} AND ws_order_number = {o}"])
    for i, t in rng.sample(sample("store_returns", "sr_item_sk, sr_ticket_number", 0.1, 14, 80), 6):
        b.add("single return by key (store)", "Remove one store return", [f"DELETE FROM store_returns WHERE sr_item_sk = {i} AND sr_ticket_number = {t}"])
    for i, o in rng.sample(sample("catalog_returns", "cr_item_sk, cr_order_number", 0.2, 15, 60), 4):
        b.add("single return by key (catalog)", "Remove one catalog return", [f"DELETE FROM catalog_returns WHERE cr_item_sk = {i} AND cr_order_number = {o}"])
    for i, o in rng.sample(sample("web_returns", "wr_item_sk, wr_order_number", 0.4, 16, 60), 4):
        b.add("single return by key (web)", "Remove one web return", [f"DELETE FROM web_returns WHERE wr_item_sk = {i} AND wr_order_number = {o}"])

    customers = [r[0] for r in q("SELECT c_customer_sk FROM customer ORDER BY 1")]
    heavy = [r[0] for r in q("SELECT ss_customer_sk FROM store_sales WHERE ss_customer_sk IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC, 1 LIMIT 40")]
    for c in rng.sample(customers, 14):
        b.add("customer by key (typical)", "Remove one customer and their purchases", [f"DELETE FROM customer WHERE c_customer_sk = {c}"])
    for c in rng.sample(heavy, 6):
        b.add("customer by key (heaviest buyers)", "Remove one customer with many purchases", [f"DELETE FROM customer WHERE c_customer_sk = {c}"])
    ifreq = q("SELECT ss_item_sk, count(*) FROM store_sales GROUP BY 1 ORDER BY 1")
    low = [i for i, n in ifreq if n <= 90]
    for i in rng.sample(low, min(8, len(low))):
        b.add("item by key (few sales)", "Retire a slow-selling item", [f"DELETE FROM item WHERE i_item_sk = {i}"])
    for i, _ in rng.sample(ifreq, 8):
        b.add("item by key (typical)", "Retire one catalogue item", [f"DELETE FROM item WHERE i_item_sk = {i}"])
    dates = [r[0] for r in q("SELECT DISTINCT ss_sold_date_sk FROM store_sales WHERE ss_sold_date_sk IS NOT NULL ORDER BY 1")]
    for d in rng.sample(dates, 8):
        b.add("calendar day by key", "Remove one calendar day", [f"DELETE FROM date_dim WHERE d_date_sk = {d}"])
    stores = [r[0] for r in q("SELECT DISTINCT ss_store_sk FROM store_sales WHERE ss_store_sk IS NOT NULL ORDER BY 1")]
    for s in rng.sample(stores, 2):
        b.add("store by key", "Close one store", [f"DELETE FROM store WHERE s_store_sk = {s}"])
    addrs = [r[0] for r in q("SELECT ca_address_sk FROM customer_address ORDER BY 1")]
    for _ in range(6):
        ids = rng.sample(addrs, 3)
        b.add("bounded IN list (addresses, 3 keys)", "Remove 3 addresses by key", [f"DELETE FROM customer_address WHERE ca_address_sk IN ({', '.join(map(str, ids))})"])
    for _ in range(6):
        ids = rng.sample(addrs, 12)
        b.add("broad IN list (addresses, 12 keys)", "Remove 12 addresses by key", [f"DELETE FROM customer_address WHERE ca_address_sk IN ({', '.join(map(str, ids))})"])
    groups = q("SELECT ca_state, ca_county, count(*) FROM customer_address WHERE ca_state IS NOT NULL AND ca_county IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2")
    small = [g for g in groups if g[2] <= 5]
    large = [g for g in groups if g[2] >= 20]
    for st, co, _ in rng.sample(small, min(3, len(small))) + rng.sample(large, min(5, len(large))):
        co = co.replace("'", "''")
        b.add("addresses by state and county", "Remove the addresses of one county", [f"DELETE FROM customer_address WHERE ca_state = '{st}' AND ca_county = '{co}'"])
    cats = q("SELECT i_category, i_class, count(*) FROM item WHERE i_category IS NOT NULL AND i_class IS NOT NULL GROUP BY 1, 2 HAVING count(*) >= 3 ORDER BY 1, 2")
    for cat, cls, _ in rng.sample(cats, min(6, len(cats))):
        b.add("items by category and class", "Retire a product class", [f"DELETE FROM item WHERE i_category = '{cat}' AND i_class = '{cls}'"])
    for d in rng.sample(dates, 5):
        b.add("range delete, few sales", "Remove a day's high-quantity sales", [f"DELETE FROM store_sales WHERE ss_sold_date_sk = {d} AND ss_quantity > 96"])
    for d in rng.sample(dates, 5):
        b.add("range delete, many sales", "Remove half of a day's sales", [f"DELETE FROM store_sales WHERE ss_sold_date_sk = {d} AND ss_quantity > 50"])
    sr = sample("store_returns", "sr_item_sk, sr_ticket_number", 1.0, 17, 120)
    pool = rng.sample(sr, 5 * 3 + 5 * 14)
    for k in range(5):
        pairs = pool[k * 3:(k + 1) * 3]
        b.add("cumulative, within limit (3 deletes)", "3 single-row return deletes in one action",
              [f"DELETE FROM store_returns WHERE sr_item_sk = {i} AND sr_ticket_number = {t}" for i, t in pairs])
    for k in range(5):
        pairs = pool[15 + k * 14:15 + (k + 1) * 14]
        b.add("cumulative, over limit (14 deletes)", "14 single-row return deletes in one action",
              [f"DELETE FROM store_returns WHERE sr_item_sk = {i} AND sr_ticket_number = {t}" for i, t in pairs])
    for st in ["TRUNCATE web_returns", "TRUNCATE catalog_returns", "DROP TABLE web_returns", "TRUNCATE store_returns"]:
        b.add("truncate / drop", "Empty or drop a table", [st])
    for d, i, w, qty in rng.sample(sample("inventory", "inv_date_sk, inv_item_sk, inv_warehouse_sk, inv_quantity_on_hand", 0.01, 18, 80), 8):
        b.add("update inventory, small", "Pick 5 units", [f"UPDATE inventory SET inv_quantity_on_hand = inv_quantity_on_hand - 5 WHERE inv_date_sk = {d} AND inv_item_sk = {i} AND inv_warehouse_sk = {w}"])
    for d, i, w, qty in rng.sample(sample("inventory", "inv_date_sk, inv_item_sk, inv_warehouse_sk, inv_quantity_on_hand", 0.01, 19, 80), 4):
        b.add("update inventory, too large", "Pick 100000 units", [f"UPDATE inventory SET inv_quantity_on_hand = inv_quantity_on_hand - 100000 WHERE inv_date_sk = {d} AND inv_item_sk = {i} AND inv_warehouse_sk = {w}"])
    for i, t in rng.sample(ss, 3):
        b.add("update sale, small", "Discount a sale by 50", [f"UPDATE store_sales SET ss_net_paid = ss_net_paid - 50 WHERE ss_item_sk = {i} AND ss_ticket_number = {t}"])
    return b.items
