-- ============================================================================
-- DukaanIQ — MySQL schema (database: dukaaniq_db)
-- Multi-tenant: every shop owner has isolated data scoped by user_id / shop_id.
-- Apply with:  mysql -u root -p < database/schema.sql
-- ============================================================================

CREATE DATABASE IF NOT EXISTS dukaaniq_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE dukaaniq_db;

-- ---------------------------------------------------------------- users
CREATE TABLE users (
    user_id       INT AUTO_INCREMENT PRIMARY KEY,
    full_name     VARCHAR(100) NOT NULL,
    email         VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(30) NOT NULL DEFAULT 'manager',
    phone         VARCHAR(30) DEFAULT NULL,
    created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_users_email (email)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- shops
CREATE TABLE shops (
    shop_id        INT AUTO_INCREMENT PRIMARY KEY,
    user_id        INT NOT NULL UNIQUE,
    shop_name      VARCHAR(150) NOT NULL,
    shop_category  VARCHAR(100) DEFAULT NULL,
    shop_location  VARCHAR(150) DEFAULT NULL,
    contact_number VARCHAR(30) DEFAULT NULL,
    description    TEXT DEFAULT NULL,
    logo_path      VARCHAR(255) DEFAULT NULL,
    is_active      TINYINT(1) NOT NULL DEFAULT 1,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_shops_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    INDEX idx_shops_user (user_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- categories (shared reference data)
CREATE TABLE categories (
    category_id   INT AUTO_INCREMENT PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL UNIQUE,
    description   VARCHAR(255) DEFAULT NULL
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- products (per-user)
CREATE TABLE products (
    product_id    INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT NOT NULL,
    product_name  VARCHAR(150) NOT NULL,
    product_id_code VARCHAR(50) DEFAULT NULL,
    category_id   INT NOT NULL,
    purchase_price DECIMAL(10,2) NOT NULL,
    selling_price  DECIMAL(10,2) NOT NULL,
    unit           VARCHAR(20) NOT NULL DEFAULT 'pcs',
    is_active      TINYINT(1) NOT NULL DEFAULT 1,
    created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_products_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_products_category FOREIGN KEY (category_id)
        REFERENCES categories(category_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_products_user (user_id),
    INDEX idx_products_category (category_id),
    INDEX idx_products_name (product_name)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- customers (per-user)
CREATE TABLE customers (
    customer_id    INT AUTO_INCREMENT PRIMARY KEY,
    user_id        INT NOT NULL,
    full_name      VARCHAR(100) NOT NULL,
    email          VARCHAR(150) DEFAULT NULL,
    phone          VARCHAR(30) DEFAULT NULL,
    city           VARCHAR(60) DEFAULT NULL,
    region         VARCHAR(20) NOT NULL DEFAULT 'North',
    registered_on  DATE NOT NULL,
    CONSTRAINT fk_customers_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    INDEX idx_customers_user (user_id),
    INDEX idx_customers_region (region)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- orders (per-user)
CREATE TABLE orders (
    order_id      INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT NOT NULL,
    customer_id   INT NOT NULL,
    order_date    DATE NOT NULL,
    status        VARCHAR(20) NOT NULL DEFAULT 'Completed',
    payment_mode  VARCHAR(20) NOT NULL DEFAULT 'Cash',
    CONSTRAINT fk_orders_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_orders_customer FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_orders_user (user_id),
    INDEX idx_orders_date (order_date),
    INDEX idx_orders_customer (customer_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- order_items (links via order/product)
CREATE TABLE order_items (
    order_item_id  INT AUTO_INCREMENT PRIMARY KEY,
    order_id       INT NOT NULL,
    product_id     INT NOT NULL,
    quantity       INT NOT NULL CHECK (quantity > 0),
    purchase_price DECIMAL(10,2) NOT NULL,
    selling_price  DECIMAL(10,2) NOT NULL,
    CONSTRAINT fk_items_order FOREIGN KEY (order_id)
        REFERENCES orders(order_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_items_product FOREIGN KEY (product_id)
        REFERENCES products(product_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    INDEX idx_items_order (order_id),
    INDEX idx_items_product (product_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- inventory (per-user)
CREATE TABLE inventory (
    inventory_id  INT AUTO_INCREMENT PRIMARY KEY,
    user_id       INT NOT NULL,
    product_id    INT NOT NULL UNIQUE,
    stock_qty     INT NOT NULL DEFAULT 0,
    min_stock     INT NOT NULL DEFAULT 10,
    location      VARCHAR(60) NOT NULL DEFAULT 'Main Store',
    last_updated  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_inventory_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_inventory_product FOREIGN KEY (product_id)
        REFERENCES products(product_id) ON UPDATE CASCADE ON DELETE CASCADE,
    INDEX idx_inventory_user (user_id),
    INDEX idx_inventory_product (product_id)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------- expenses (per-user)
CREATE TABLE expenses (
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

-- ---------------------------------------------------------------- forecasts (per-user)
CREATE TABLE sales_forecasts (
    forecast_id       INT AUTO_INCREMENT PRIMARY KEY,
    user_id           INT NOT NULL,
    forecast_date     DATE NOT NULL,
    predicted_revenue DECIMAL(12,2) NOT NULL,
    lower_bound       DECIMAL(12,2) DEFAULT NULL,
    upper_bound       DECIMAL(12,2) DEFAULT NULL,
    model_name        VARCHAR(80) NOT NULL,
    created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_forecasts_user FOREIGN KEY (user_id)
        REFERENCES users(user_id) ON UPDATE CASCADE ON DELETE CASCADE,
    INDEX idx_forecasts_user (user_id),
    INDEX idx_forecast_date (forecast_date)
) ENGINE=InnoDB;
