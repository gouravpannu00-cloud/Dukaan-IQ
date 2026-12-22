-- DukaanIQ sample data (static catalogue + customers).
-- Orders are generated deterministically by:  python -m database.seed
-- (the same script also auto-creates the admin user on first app start).
USE dukaaniq_db;

-- categories
INSERT INTO categories (category_id, category_name, description) VALUES (1, 'Electronics', 'Gadgets, audio and mobile accessories');
INSERT INTO categories (category_id, category_name, description) VALUES (2, 'Groceries', 'Daily food essentials and staples');
INSERT INTO categories (category_id, category_name, description) VALUES (3, 'Clothing', 'Men's and women's apparel');
INSERT INTO categories (category_id, category_name, description) VALUES (4, 'Home & Kitchen', 'Cookware, appliances and home items');
INSERT INTO categories (category_id, category_name, description) VALUES (5, 'Personal Care', 'Hygiene and grooming products');
INSERT INTO categories (category_id, category_name, description) VALUES (6, 'Beverages', 'Drinks, juices, tea and coffee');

-- products
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (1, 'Wireless Earbuds', 1, 1299, 1999, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (2, 'Bluetooth Speaker', 1, 899, 1499, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (3, 'Power Bank 10000mAh', 1, 799, 1299, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (4, 'Smartphone Stand', 1, 249, 499, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (5, 'USB-C Fast Cable', 1, 149, 299, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (6, 'Basmati Rice 5kg', 2, 329, 449, 'pack');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (7, 'Toor Dal 1kg', 2, 139, 189, 'pack');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (8, 'Whole Wheat Atta 10kg', 2, 379, 499, 'pack');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (9, 'Sugar 1kg', 2, 42, 55, 'pack');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (10, 'Sunflower Oil 1L', 2, 129, 165, 'bottle');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (11, 'Tea Powder 250g', 2, 119, 160, 'pack');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (12, 'Cotton T-Shirt', 3, 299, 599, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (13, 'Casual Shirt', 3, 599, 1199, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (14, 'Slim-Fit Jeans', 3, 899, 1799, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (15, 'Printed Kurti', 3, 699, 1399, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (16, 'Non-Stick Cookware Set', 4, 1199, 2199, 'set');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (17, 'Pressure Cooker 5L', 4, 899, 1599, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (18, 'Ceramic Dinner Set', 4, 999, 1899, 'set');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (19, 'Cotton Bedsheet', 4, 499, 999, 'pcs');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (20, 'Shampoo 340ml', 5, 149, 229, 'bottle');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (21, 'Bathing Soap (Pack of 3)', 5, 99, 149, 'pack');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (22, 'Face Wash 150ml', 5, 129, 199, 'tube');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (23, 'Hand Wash 500ml', 5, 79, 119, 'bottle');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (24, 'Cold Drink 750ml', 6, 35, 45, 'bottle');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (25, 'Orange Juice 1L', 6, 99, 130, 'pack');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (26, 'Coffee Powder 200g', 6, 179, 249, 'pack');
INSERT INTO products (product_id, product_name, category_id, purchase_price, selling_price, unit) VALUES (27, 'Energy Drink 250ml', 6, 60, 85, 'can');

-- customers
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (1, 'Aarav Sharma', 'aarav1@example.com', '9800000001', 'Delhi', 'North', CURDATE() - INTERVAL 397 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (2, 'Priya Patel', 'priya2@example.com', '9800000002', 'Ahmedabad', 'West', CURDATE() - INTERVAL 394 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (3, 'Rohit Verma', 'rohit3@example.com', '9800000003', 'Lucknow', 'North', CURDATE() - INTERVAL 391 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (4, 'Sneha Iyer', 'sneha4@example.com', '9800000004', 'Chennai', 'South', CURDATE() - INTERVAL 388 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (5, 'Karan Mehta', 'karan5@example.com', '9800000005', 'Mumbai', 'West', CURDATE() - INTERVAL 385 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (6, 'Ananya Gupta', 'ananya6@example.com', '9800000006', 'Kolkata', 'East', CURDATE() - INTERVAL 382 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (7, 'Vikram Singh', 'vikram7@example.com', '9800000007', 'Jaipur', 'North', CURDATE() - INTERVAL 379 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (8, 'Divya Nair', 'divya8@example.com', '9800000008', 'Kochi', 'South', CURDATE() - INTERVAL 376 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (9, 'Rahul Yadav', 'rahul9@example.com', '9800000009', 'Patna', 'East', CURDATE() - INTERVAL 373 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (10, 'Meera Joshi', 'meera10@example.com', '9800000010', 'Pune', 'West', CURDATE() - INTERVAL 370 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (11, 'Arjun Reddy', 'arjun11@example.com', '9800000011', 'Hyderabad', 'South', CURDATE() - INTERVAL 367 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (12, 'Kavita Singh', 'kavita12@example.com', '9800000012', 'Delhi', 'North', CURDATE() - INTERVAL 364 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (13, 'Manish Kumar', 'manish13@example.com', '9800000013', 'Varanasi', 'North', CURDATE() - INTERVAL 361 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (14, 'Pooja Desai', 'pooja14@example.com', '9800000014', 'Surat', 'West', CURDATE() - INTERVAL 358 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (15, 'Sanjay Bose', 'sanjay15@example.com', '9800000015', 'Kolkata', 'East', CURDATE() - INTERVAL 355 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (16, 'Neha Kulkarni', 'neha16@example.com', '9800000016', 'Pune', 'West', CURDATE() - INTERVAL 352 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (17, 'Aditya Rao', 'aditya17@example.com', '9800000017', 'Bengaluru', 'South', CURDATE() - INTERVAL 349 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (18, 'Shreya Mishra', 'shreya18@example.com', '9800000018', 'Indore', 'North', CURDATE() - INTERVAL 346 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (19, 'Nikhil Agrawal', 'nikhil19@example.com', '9800000019', 'Nagpur', 'West', CURDATE() - INTERVAL 343 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (20, 'Ishita Kapoor', 'ishita20@example.com', '9800000020', 'Delhi', 'North', CURDATE() - INTERVAL 340 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (21, 'Varun Menon', 'varun21@example.com', '9800000021', 'Kochi', 'South', CURDATE() - INTERVAL 337 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (22, 'Anjali Tiwari', 'anjali22@example.com', '9800000022', 'Lucknow', 'North', CURDATE() - INTERVAL 334 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (23, 'Deepak Choudhary', 'deepak23@example.com', '9800000023', 'Jaipur', 'North', CURDATE() - INTERVAL 331 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (24, 'Ritu Saxena', 'ritu24@example.com', '9800000024', 'Kanpur', 'North', CURDATE() - INTERVAL 328 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (25, 'Manoj Pillai', 'manoj25@example.com', '9800000025', 'Chennai', 'South', CURDATE() - INTERVAL 325 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (26, 'Sunita Devi', 'sunita26@example.com', '9800000026', 'Patna', 'East', CURDATE() - INTERVAL 322 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (27, 'Harsh Vardhan', 'harsh27@example.com', '9800000027', 'Delhi', 'North', CURDATE() - INTERVAL 319 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (28, 'Pallavi Shah', 'pallavi28@example.com', '9800000028', 'Mumbai', 'West', CURDATE() - INTERVAL 316 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (29, 'Kiran Bhosale', 'kiran29@example.com', '9800000029', 'Pune', 'West', CURDATE() - INTERVAL 313 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (30, 'Ashish Pandey', 'ashish30@example.com', '9800000030', 'Varanasi', 'North', CURDATE() - INTERVAL 310 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (31, 'Rekha Nambiar', 'rekha31@example.com', '9800000031', 'Bengaluru', 'South', CURDATE() - INTERVAL 307 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (32, 'Suraj Malhotra', 'suraj32@example.com', '9800000032', 'Delhi', 'North', CURDATE() - INTERVAL 304 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (33, 'Tanya Bhatt', 'tanya33@example.com', '9800000033', 'Ahmedabad', 'West', CURDATE() - INTERVAL 301 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (34, 'Imran Sheikh', 'imran34@example.com', '9800000034', 'Hyderabad', 'South', CURDATE() - INTERVAL 298 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (35, 'Lakshmi Prasad', 'lakshmi35@example.com', '9800000035', 'Chennai', 'South', CURDATE() - INTERVAL 295 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (36, 'Gaurav Thakur', 'gaurav36@example.com', '9800000036', 'Patna', 'East', CURDATE() - INTERVAL 292 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (37, 'Nisha Verma', 'nisha37@example.com', '9800000037', 'Jaipur', 'North', CURDATE() - INTERVAL 289 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (38, 'Rajat Jain', 'rajat38@example.com', '9800000038', 'Indore', 'North', CURDATE() - INTERVAL 286 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (39, 'Farhan Ali', 'farhan39@example.com', '9800000039', 'Kolkata', 'East', CURDATE() - INTERVAL 283 DAY);
INSERT INTO customers (customer_id, full_name, email, phone, city, region, registered_on) VALUES (40, 'Swati More', 'swati40@example.com', '9800000040', 'Mumbai', 'West', CURDATE() - INTERVAL 280 DAY);

-- inventory (a few products are deliberately low / out of stock)
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (1, 42, 15);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (2, 8, 15);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (3, 35, 12);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (4, 0, 20);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (5, 120, 30);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (6, 85, 25);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (7, 64, 20);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (8, 9, 20);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (9, 210, 50);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (10, 96, 30);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (11, 58, 15);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (12, 74, 20);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (13, 31, 10);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (14, 26, 10);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (15, 5, 12);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (16, 18, 6);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (17, 14, 6);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (18, 11, 5);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (19, 0, 10);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (20, 88, 20);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (21, 140, 30);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (22, 67, 15);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (23, 52, 15);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (24, 260, 60);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (25, 44, 15);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (26, 39, 12);
INSERT INTO inventory (product_id, stock_qty, min_stock) VALUES (27, 7, 24);
