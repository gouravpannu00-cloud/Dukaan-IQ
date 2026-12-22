-- ============================================================================
-- DukaanIQ — Migration 001: Multi-tenancy & Shop Management
-- Applies to existing dukaaniq_db (MySQL) or instance/dukaaniq.db (SQLite).
-- Idempotent: safe to re-run.
--
-- Adds:
--   shops            — one shop per registered user (owner)
--   expenses         — user-specific expense records
-- user_id columns on: products, customers, orders, inventory, sales_forecasts
-- ============================================================================

-- ---------------------------------------------------------------- shops
CREATE TABLE IF NOT EXISTS shops (
    shop_id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id          INT NOT NULL UNIQUE,
    shop_name        VARCHAR(150) NOT NULL,
    shop_category    VARCHAR(100) DEFAULT NULL,
    shop_location    VARCHAR(150) DEFAULT NULL,
    contact_number   VARCHAR(30) DEFAULT NULL,
    description      TEXT DEFAULT NULL,
    logo_path        VARCHAR(255) DEFAULT NULL,
    is_active        TINYINT(1) NOT NULL DEFAULT 1,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_shops_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    INDEX idx_shops_user (user_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- expenses
CREATE TABLE IF NOT EXISTS expenses (
    expense_id       INT AUTO_INCREMENT PRIMARY KEY,
    user_id          INT NOT NULL,
    expense_category VARCHAR(100) NOT NULL,
    description      VARCHAR(255) NOT NULL,
    amount           DECIMAL(12,2) NOT NULL,
    expense_date     DATE NOT NULL,
    created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_expenses_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    INDEX idx_expenses_user (user_id),
    INDEX idx_expenses_date (expense_date)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- user_id on products
ALTER TABLE products ADD COLUMN user_id INT NULL;
UPDATE products SET user_id = 1 WHERE user_id IS NULL;
ALTER TABLE products MODIFY user_id INT NOT NULL;
ALTER TABLE products ADD CONSTRAINT fk_products_user FOREIGN KEY (user_id)
    REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS idx_products_user ON products(user_id);

-- ---------------------------------------------------------------- user_id on customers
ALTER TABLE customers ADD COLUMN user_id INT NULL;
UPDATE customers SET user_id = 1 WHERE user_id IS NULL;
ALTER TABLE customers MODIFY user_id INT NOT NULL;
ALTER TABLE customers ADD CONSTRAINT fk_customers_user FOREIGN KEY (user_id)
    REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS idx_customers_user ON customers(user_id);

-- ---------------------------------------------------------------- user_id on orders
ALTER TABLE orders ADD COLUMN user_id INT NULL;
UPDATE orders SET user_id = 1 WHERE user_id IS NULL;
ALTER TABLE orders MODIFY user_id INT NOT NULL;
ALTER TABLE orders ADD CONSTRAINT fk_orders_user FOREIGN KEY (user_id)
    REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);

-- ---------------------------------------------------------------- user_id on inventory
ALTER TABLE inventory ADD COLUMN user_id INT NULL;
UPDATE inventory SET user_id = 1 WHERE user_id IS NULL;
ALTER TABLE inventory MODIFY user_id INT NOT NULL;
ALTER TABLE inventory ADD CONSTRAINT fk_inventory_user FOREIGN KEY (user_id)
    REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS idx_inventory_user ON inventory(user_id);

-- ---------------------------------------------------------------- user_id on sales_forecasts
ALTER TABLE sales_forecasts ADD COLUMN user_id INT NULL;
UPDATE sales_forecasts SET user_id = 1 WHERE user_id IS NULL;
ALTER TABLE sales_forecasts MODIFY user_id INT NOT NULL;
ALTER TABLE sales_forecasts ADD CONSTRAINT fk_forecasts_user FOREIGN KEY (user_id)
    REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE;
CREATE INDEX IF NOT EXISTS idx_forecasts_user ON sales_forecasts(user_id);

-- ---------------------------------------------------------------- seed default shop for demo admin
INSERT IGNORE INTO shops (user_id, shop_name, shop_category, shop_location, contact_number, description)
SELECT user_id, 'DukaanIQ Demo Store', 'General Store', 'Demo Location', NULL,
       'Default shop created during multi-tenancy migration.'
FROM users WHERE email = 'admin@dukaaniq.com' LIMIT 1;
