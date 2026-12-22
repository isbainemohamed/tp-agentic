CREATE TABLE customers (id INTEGER PRIMARY KEY, name TEXT, email TEXT, tier TEXT);
CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER, product TEXT, price REAL, status TEXT,
                     placed_on TEXT, delivered_on TEXT, carrier TEXT, tracking TEXT, eta TEXT);
CREATE TABLE tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, customer_id INTEGER, topic TEXT, summary TEXT, status TEXT DEFAULT 'open');
CREATE TABLE refunds (id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, amount REAL, reason TEXT, status TEXT);

INSERT INTO customers VALUES (1,'Amina Benali','amina@example.com','gold'),(2,'Lucas Martin','lucas@example.com','standard'),
 (3,'Sofia Rossi','sofia@example.com','standard'),(4,'Yassine El Idrissi','yassine@example.com','gold');

INSERT INTO orders VALUES
 (1001,1,'Wireless Headphones',89.90,'delivered','2026-01-02','2026-01-05','DHL','DH123456','2026-01-05'),
 (1002,1,'Laptop Stand',45.00,'shipped','2026-01-10',NULL,'UPS','UP778812','2026-01-17'),
 (1003,2,'Mechanical Keyboard',129.00,'delivered','2025-11-15','2025-11-20','DHL','DH998877','2025-11-20'),
 (1004,2,'HD Webcam',59.99,'processing','2026-01-14',NULL,NULL,NULL,'2026-01-20'),
 (1005,3,'Smart Watch',249.00,'delivered','2026-01-07','2026-01-10','FedEx','FX554433','2026-01-10'),
 (1006,3,'Phone Case',19.90,'delivered','2025-12-30','2026-01-02','DHL','DH112233','2026-01-02'),
 (1007,4,'USB-C Dock',79.00,'shipped','2026-01-11',NULL,'UPS','UP990011','2026-01-16');
