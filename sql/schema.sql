-- Game store tables, same CREATE TABLE statements as Phase 2.
-- init_db.py creates the database itself and then runs this file.

-- Entity: Developer
CREATE TABLE Developer (
    developer_id   INT PRIMARY KEY,
    name           VARCHAR(100) NOT NULL,
    country        VARCHAR(50),
    founding_year  INT
);

-- Entity: Customer (email is a candidate key)
CREATE TABLE Customer (
    customer_id  INT PRIMARY KEY,
    name         VARCHAR(100) NOT NULL,
    email        VARCHAR(100) NOT NULL UNIQUE,
    country      VARCHAR(50)
);

-- Entity: Game
-- 1:N "develops" (Developer 1 - N Game), Game has total participation
--   -> developer_id foreign key, NOT NULL
CREATE TABLE Game (
    game_id               INT PRIMARY KEY,
    title                 VARCHAR(100) NOT NULL,
    genre                 VARCHAR(50),
    price                 DECIMAL(6,2) NOT NULL,
    monthly_player_count  INT,
    developer_id          INT NOT NULL,
    FOREIGN KEY (developer_id) REFERENCES Developer(developer_id)
);

-- Entity: Purchase
-- 1:N "makes" (Customer 1 - N Purchase), Purchase has total participation
--   -> customer_id foreign key, NOT NULL
-- 1:N "for" (Game 1 - N Purchase), Purchase has total participation
--   -> game_id foreign key, NOT NULL
CREATE TABLE Purchase (
    purchase_id    INT PRIMARY KEY,
    total_price    DECIMAL(6,2) NOT NULL,
    discount_rate  DECIMAL(3,2) NOT NULL,  -- 0.25 = 25% off
    customer_id    INT NOT NULL,
    game_id        INT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES Customer(customer_id),
    FOREIGN KEY (game_id) REFERENCES Game(game_id)
);
