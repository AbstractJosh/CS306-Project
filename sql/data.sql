-- Sample data. Developers and games come from Phase 2. Customers and purchases are made up.
-- game_id = Steam App ID, price = Steam US list price (USD)
-- monthly_player_count = peak concurrent players over the last 30 days (SteamDB, 1 Nov 2026)

INSERT INTO Developer (developer_id, name, country, founding_year) VALUES
(1,  'Valve',                        'USA',         1996),
(2,  'FromSoftware',                 'Japan',       1986),
(3,  'NetEase Games',                'China',       1997),
(4,  'Kuro Games',                   'China',       2014),
(5,  'Respawn Entertainment',        'USA',         2010),
(6,  'Gameplay Group International', 'USA',         2025),
(7,  'Studio MDHR',                  'Canada',      2013),
(8,  'CD Projekt Red',               'Poland',      2002),
(9,  'Embark Studios',               'Sweden',      2018),
(10, 'Insomniac Games',              'USA',         1994),
(11, 'NetherRealm Studios',          'USA',         2010),
(12, 'Blizzard Entertainment',       'USA',         1991),
(13, 'PUBG Corporation',             'South Korea', 2017),
(14, 'Hopoo Games',                  'USA',         2012),
(15, 'Arsi "Hakita" Patala',         'Finland',     NULL),  -- solo developer, no studio founding year
(16, 'Sandfall Interactive',         'France',      2020);

INSERT INTO Game (game_id, title, genre, price, monthly_player_count, developer_id) VALUES
(730,     'Counter-Strike 2',                      'FPS',              0.00,  1404227, 1),
(2622380, 'ELDEN RING NIGHTREIGN',                 'Souls-like',       39.99, 31796,   2),
(2767030, 'Marvel Rivals',                         'Hero Shooter',     0.00,  91784,   3),
(3513350, 'Wuthering Waves',                       'Open World RPG',   0.00,  25572,   4),
(1172470, 'Apex Legends',                          'Battle Royale',    0.00,  239111,  5),
(2424420, 'Avatar Legends: The Fighting Game',     'Fighting',         29.99, 1262,    6),
(268910,  'Cuphead',                               'Platformer',       19.99, 3837,    7),
(1091500, 'Cyberpunk 2077',                        'Open World RPG',   59.99, 187215,  8),
(570940,  'DARK SOULS: REMASTERED',                'Souls-like',       39.99, 6869,    2),
(1422450, 'Deadlock',                              'MOBA',             0.00,  303347,  1),
(1245620, 'ELDEN RING',                            'Souls-like',       59.99, 41641,   2),
(2073850, 'THE FINALS',                            'FPS',              0.00,  32330,   9),
(2651280, 'Marvel''s Spider-Man 2',                'Action-Adventure', 59.99, 5627,    10),
(1971870, 'Mortal Kombat 1',                       'Fighting',         49.99, 2712,    11),
(2357570, 'Overwatch',                             'Hero Shooter',     0.00,  104935,  12),
(578080,  'PUBG: BATTLEGROUNDS',                   'Battle Royale',    0.00,  817009,  13),
(632360,  'Risk of Rain 2',                        'Roguelike',        24.99, 46161,   14),
(1229490, 'ULTRAKILL',                             'FPS',              29.99, 4745,    15),
(292030,  'The Witcher 3: Wild Hunt - Remastered', 'Open World RPG',   49.99, 137724,  8),
(1903340, 'Clair Obscur: Expedition 33',           'Turn-Based RPG',   49.99, 8457,    16);

INSERT INTO Customer (customer_id, name, email, country) VALUES
(1, 'Deniz Arslan',   'deniz.arslan@example.com',   'Turkey'),
(2, 'Maya Lindholm',  'maya.lindholm@example.com',  'Sweden'),
(3, 'Tom Becker',     'tom.becker@example.com',     'Germany'),
(4, 'Aiko Mori',      'aiko.mori@example.com',      'Japan'),
(5, 'Lucas Moreau',   'lucas.moreau@example.com',   'France'),
(6, 'Elif Sahin',     'elif.sahin@example.com',     'Turkey'),
(7, 'Grace Holloway', 'grace.holloway@example.com', 'USA'),
(8, 'Pawel Nowicki',  'pawel.nowicki@example.com',  'Poland');

-- total_price = game price * (1 - discount_rate)
INSERT INTO Purchase (purchase_id, total_price, discount_rate, customer_id, game_id) VALUES
(1,  19.99, 0.00, 1, 268910),
(2,  44.99, 0.25, 1, 1245620),
(3,  24.00, 0.60, 2, 1091500),
(4,  25.00, 0.50, 8, 292030),
(5,  23.99, 0.20, 3, 1229490),
(6,  8.25,  0.67, 3, 632360),
(7,  49.99, 0.00, 5, 1903340),
(8,  35.99, 0.10, 4, 2622380),
(9,  20.00, 0.50, 4, 570940),
(10, 35.99, 0.40, 7, 2651280),
(11, 13.99, 0.30, 6, 268910),
(12, 59.99, 0.00, 7, 1245620);
