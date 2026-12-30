CREATE TABLE customer (cust_id INTEGER PRIMARY KEY, cust_name TEXT, state TEXT);
CREATE TABLE shipment (
  ship_id INTEGER PRIMARY KEY,
  cust_id INTEGER,
  ship_date DATE,
  weight REAL,
  FOREIGN KEY (cust_id) REFERENCES customer(cust_id)
);
