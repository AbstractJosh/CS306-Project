-- creates tables, same as phase 2, run by init_db.py

-- developer
CREATE TABLE Developer (
    developer_id   INT PRIMARY KEY,
    name           VARCHAR(100) NOT NULL,
    country        VARCHAR(50),
    founding_year  INT
);

-- customer, email is candidate key
CREATE TABLE Customer (
    customer_id  INT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    email        VARCHAR(100) NOT NULL UNIQUE,
    country      VARCHAR(50)
);

-- game
-- 1:n develops, every game needs one developer, so developer_id is not null
CREATE TABLE Game (
    game_id               INT PRIMARY KEY,
    title                 VARCHAR(100) NOT NULL,
    genre                 VARCHAR(50),
    price                 DECIMAL(6,2) NOT NULL,
    monthly_player_count  INT,
    developer_id          INT NOT NULL,
    FOREIGN KEY (developer_id) REFERENCES Developer(developer_id)
);

-- purchase
-- 1:n makes (customer) and 1:n for (game), every purchase needs both, so both ids are not null
CREATE TABLE Purchase (
    purchase_id    INT PRIMARY KEY,
    total_price    DECIMAL(6,2) NOT NULL,
    discount_rate  DECIMAL(3,2) NOT NULL,  -- 0.25 = 25% off
    customer_id    INT NOT NULL,
    game_id        INT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES Customer(customer_id),
    FOREIGN KEY (game_id) REFERENCES Game(game_id)
);
