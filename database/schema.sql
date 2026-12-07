-- #############################################################
--   CARGO365PLUS — ОСНОВНАЯ СХЕМА БАЗЫ ДАННЫХ
-- #############################################################

-- ==============================
-- 1. USERS — клиенты TG
-- ==============================
CREATE TABLE IF NOT EXISTS users (
    user_id          BIGINT PRIMARY KEY,
    full_name        VARCHAR(120),
    phone            VARCHAR(40),
    username         VARCHAR(120),
    language         VARCHAR(10) DEFAULT 'ru',
    pvz_id           INTEGER,
    referral_id      BIGINT,
    bonus_balance    NUMERIC(10,2) DEFAULT 0,
    created_at       TIMESTAMP DEFAULT NOW()
);

-- ==============================
-- 2. ROLES — роли работников
-- ==============================
CREATE TABLE IF NOT EXISTS roles (
    id SERIAL PRIMARY KEY,
    name VARCHAR(50) UNIQUE
);

INSERT INTO roles(name) VALUES
('superadmin'),
('admin'),
('warehouse_worker_iwu'),
('warehouse_worker_khudjand'),
('pvz_worker'),
('courier')
ON CONFLICT DO NOTHING;

-- ==============================
-- 3. WORKERS — сотрудники
-- ==============================
CREATE TABLE IF NOT EXISTS workers (
    worker_id    BIGINT PRIMARY KEY,
    full_name    VARCHAR(120),
    role_id      INTEGER REFERENCES roles(id),
    warehouse    VARCHAR(50),
    pvz_id       INTEGER,
    created_at   TIMESTAMP DEFAULT NOW()
);

-- ==============================
-- 4. PVZ — пункты выдачи
-- ==============================
CREATE TABLE IF NOT EXISTS pvz (
    id SERIAL PRIMARY KEY,
    name VARCHAR(200) UNIQUE,
    address VARCHAR(300),
    city VARCHAR(100),
    created_at TIMESTAMP DEFAULT NOW(),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO pvz(name, address, city) VALUES
('19-й микрорайон Худжанд', '19-й микрорайон, г. Худжанд', 'Худжанд'),
('Спитаменский район', 'Центр района, Спитамен', 'Спитамен')
ON CONFLICT DO NOTHING;

ALTER TABLE pvz ADD COLUMN IF NOT EXISTS presence VARCHAR(16) NOT NULL DEFAULT 'open';
ALTER TABLE pvz ADD COLUMN IF NOT EXISTS presence_until TIMESTAMPTZ;
ALTER TABLE pvz ADD COLUMN IF NOT EXISTS presence_updated_by BIGINT;
ALTER TABLE pvz ADD COLUMN IF NOT EXISTS presence_updated_at TIMESTAMPTZ;
ALTER TABLE pvz ADD COLUMN IF NOT EXISTS contact_telegram_id BIGINT;
ALTER TABLE pvz ADD COLUMN IF NOT EXISTS contact_username VARCHAR(64);

CREATE TABLE IF NOT EXISTS pvz_operators (
    telegram_id BIGINT NOT NULL,
    pvz_id INTEGER NOT NULL REFERENCES pvz(id),
    PRIMARY KEY (telegram_id, pvz_id)
);

-- ==============================
-- 5. PACKAGES — мелкие посылки
-- ==============================
CREATE TABLE IF NOT EXISTS packages (
    id SERIAL PRIMARY KEY,
    track_number VARCHAR(120) UNIQUE,
    user_id BIGINT REFERENCES users(user_id),
    description TEXT,
    pvz_id INTEGER REFERENCES pvz(id),
    status VARCHAR(100) DEFAULT 'Ожидается на складе ИУ',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ==============================
-- 6. BOXES — боксы
-- ==============================
CREATE TABLE IF NOT EXISTS boxes (
    id SERIAL PRIMARY KEY,
    box_code VARCHAR(120) UNIQUE,
    pvz_id INTEGER REFERENCES pvz(id),
    status VARCHAR(50) DEFAULT 'open',
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- ==============================
-- 7. BOX_ITEMS — связи
-- ==============================
CREATE TABLE IF NOT EXISTS box_items (
    id SERIAL PRIMARY KEY,
    box_id INTEGER REFERENCES boxes(id),
    package_id INTEGER REFERENCES packages(id),
    added_at TIMESTAMP DEFAULT NOW(),
    UNIQUE(box_id, package_id)
);

-- Расходы на закрытый бокс. Международная логистика — после прибытия на ПВЗ.
CREATE TABLE IF NOT EXISTS box_expenses (
    box_id INTEGER PRIMARY KEY REFERENCES boxes(id),
    rate_per_place NUMERIC(12,4) NOT NULL DEFAULT 0,
    rate_per_kg NUMERIC(12,4) NOT NULL DEFAULT 0,
    internal_delivery NUMERIC(12,2) NOT NULL DEFAULT 0,
    packaging NUMERIC(12,2) NOT NULL DEFAULT 0,
    international_logistics NUMERIC(12,2),
    updated_by BIGINT,
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Поставка: несколько боксов везут вместе. Места — коробки, не посылки.
CREATE TABLE IF NOT EXISTS cargo_shipments (
    id SERIAL PRIMARY KEY,
    places INTEGER NOT NULL DEFAULT 0,
    rate_per_place NUMERIC(12,4) NOT NULL DEFAULT 0,
    weight_kg NUMERIC(12,3) NOT NULL DEFAULT 0,
    rate_per_kg NUMERIC(12,4) NOT NULL DEFAULT 0,
    internal_delivery NUMERIC(12,2) NOT NULL DEFAULT 0,
    local_cost NUMERIC(12,2),
    created_by BIGINT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cargo_shipment_boxes (
    shipment_id INTEGER NOT NULL REFERENCES cargo_shipments(id) ON DELETE CASCADE,
    box_id INTEGER NOT NULL REFERENCES boxes(id),
    PRIMARY KEY (shipment_id, box_id),
    UNIQUE (box_id)
);

CREATE TABLE IF NOT EXISTS food_venues (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    sign_photo VARCHAR(80),
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS food_dishes (
    id SERIAL PRIMARY KEY,
    venue_id INTEGER NOT NULL REFERENCES food_venues(id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    price NUMERIC(12,2) NOT NULL,
    photo VARCHAR(80),
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS cargo_shipment_extras (
    id SERIAL PRIMARY KEY,
    shipment_id INTEGER NOT NULL REFERENCES cargo_shipments(id) ON DELETE CASCADE,
    title VARCHAR(80) NOT NULL,
    amount NUMERIC(12,2) NOT NULL DEFAULT 0,
    sort_order INTEGER NOT NULL DEFAULT 0
);

-- ==============================
-- 8. ORDERS — большие грузы
-- ==============================
CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(user_id),
    route VARCHAR(200),
    total_volume NUMERIC(12,3),
    total_weight NUMERIC(12,3),
    price NUMERIC(12,2),
    created_at TIMESTAMP DEFAULT NOW()
);

-- ==============================
-- 9. REFERRALS — учёт бонусов
-- ==============================
CREATE TABLE IF NOT EXISTS referrals (
    id SERIAL PRIMARY KEY,
    referrer_id BIGINT REFERENCES users(user_id),
    invited_id BIGINT REFERENCES users(user_id),
    order_id INTEGER REFERENCES orders(id),
    bonus_given NUMERIC(10,2),
    created_at TIMESTAMP DEFAULT NOW()
);

-- ==============================
-- 10. PACKAGE_HISTORY — статусы
-- ==============================
CREATE TABLE IF NOT EXISTS package_history (
    id SERIAL PRIMARY KEY,
    package_id INTEGER REFERENCES packages(id),
    status VARCHAR(120),
    timestamp TIMESTAMP DEFAULT NOW()
);

-- ==============================
-- 11. REVIEWS — отзывы клиентов
-- ==============================
CREATE TABLE IF NOT EXISTS reviews (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(user_id),
    package_id INTEGER REFERENCES packages(id),
    rating INTEGER CHECK (rating BETWEEN 1 AND 5),
    comment TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    is_published BOOLEAN DEFAULT TRUE
);
-- ==============================
-- 12. SCAN_LOG — анти-дублирование
-- ==============================
CREATE TABLE IF NOT EXISTS scan_log (
    id SERIAL PRIMARY KEY,
    worker_id BIGINT,
    scanned_code VARCHAR(200),
    scan_time TIMESTAMP DEFAULT NOW(),
    UNIQUE(worker_id, scanned_code)
);

-- ==============================
-- 13. SETTINGS — глобальные настройки
-- ==============================
CREATE TABLE IF NOT EXISTS settings (
    id SERIAL PRIMARY KEY,
    key VARCHAR(120) UNIQUE,
    value TEXT
);

-- ==============================
-- 14. ADDITIONAL_SERVICES — каталог доп. услуг
-- ==============================
CREATE TABLE IF NOT EXISTS additional_services (
    id SERIAL PRIMARY KEY,
    service_key VARCHAR(64) UNIQUE NOT NULL,
    name_ru VARCHAR(200) NOT NULL,
    name_tj VARCHAR(200) NOT NULL,
    name_uz VARCHAR(200) NOT NULL,
    description_ru TEXT NOT NULL,
    description_tj TEXT NOT NULL,
    description_uz TEXT NOT NULL,
    pricing_note_ru TEXT NOT NULL,
    pricing_note_tj TEXT NOT NULL,
    pricing_note_uz TEXT NOT NULL,
    base_price NUMERIC(12,2) NOT NULL DEFAULT 0,
    insurance_percent NUMERIC(5,2),
    insurance_min_price NUMERIC(12,2),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- ==============================
-- 15. SERVICE_REQUESTS — заявки на доп. услуги
-- ==============================
CREATE TABLE IF NOT EXISTS service_requests (
    id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(user_id),
    package_id INTEGER REFERENCES packages(id),
    track_number VARCHAR(120) NOT NULL,
    service_key VARCHAR(64) NOT NULL REFERENCES additional_services(service_key),
    declared_value NUMERIC(12,2),
    base_price NUMERIC(12,2) NOT NULL,
    discount_percent NUMERIC(5,2) NOT NULL DEFAULT 0,
    final_price NUMERIC(12,2) NOT NULL,
    loyalty_level VARCHAR(20) NOT NULL DEFAULT 'starter',
    comment TEXT,
    photo_report_required BOOLEAN NOT NULL DEFAULT TRUE,
    status VARCHAR(20) NOT NULL DEFAULT 'new',
    assigned_worker_id BIGINT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_service_requests_user_id ON service_requests(user_id);
CREATE INDEX IF NOT EXISTS idx_service_requests_status ON service_requests(status);
CREATE INDEX IF NOT EXISTS idx_service_requests_created_at ON service_requests(created_at DESC);

-- ==============================
-- 16. SERVICE_REQUEST_REPORTS — фото/видео отчеты
-- ==============================
CREATE TABLE IF NOT EXISTS service_request_reports (
    id SERIAL PRIMARY KEY,
    request_id INTEGER NOT NULL REFERENCES service_requests(id) ON DELETE CASCADE,
    media_type VARCHAR(20) NOT NULL, -- photo | video | document
    file_id VARCHAR(255) NOT NULL,
    caption TEXT,
    created_by BIGINT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_service_reports_request_id ON service_request_reports(request_id);

-- ==============================
-- 17. SERVICE_REQUEST_STATUS_LOG — журнал статусов заявок
-- ==============================
CREATE TABLE IF NOT EXISTS service_request_status_log (
    id SERIAL PRIMARY KEY,
    request_id INTEGER NOT NULL REFERENCES service_requests(id) ON DELETE CASCADE,
    old_status VARCHAR(20),
    new_status VARCHAR(20) NOT NULL,
    changed_by BIGINT,
    note TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_service_status_log_request_id ON service_request_status_log(request_id);

-- ==============================
-- 18. MARKET_LISTINGS — объявления пользователей (маркет)
-- ==============================
CREATE TABLE IF NOT EXISTS market_listings (
    id SERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(user_id),
    title VARCHAR(140) NOT NULL,
    description TEXT,
    price NUMERIC(12,2),
    currency VARCHAR(8) DEFAULT 'TJS',
    category VARCHAR(40),
    contact VARCHAR(160),
    photos TEXT DEFAULT '[]',          -- JSON-массив имён файлов
    city VARCHAR(20),                   -- khujand | spitamen
    condition VARCHAR(16),              -- new | used
    status VARCHAR(20) NOT NULL DEFAULT 'pending', -- pending | approved | rejected
    reject_reason TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_market_listings_status ON market_listings(status);
CREATE INDEX IF NOT EXISTS idx_market_listings_user ON market_listings(user_id);
CREATE INDEX IF NOT EXISTS idx_market_listings_created_at ON market_listings(created_at DESC);

CREATE TABLE IF NOT EXISTS market_seller_reviews (
    id SERIAL PRIMARY KEY,
    seller_id BIGINT NOT NULL REFERENCES users(user_id),
    author_id BIGINT NOT NULL REFERENCES users(user_id),
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    UNIQUE (seller_id, author_id)
);

CREATE INDEX IF NOT EXISTS idx_market_seller_reviews_seller ON market_seller_reviews(seller_id);

CREATE TABLE IF NOT EXISTS user_notifications (
    id SERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    kind VARCHAR(32) NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    read_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_user_notifications_user_created
    ON user_notifications (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_user_notifications_unread
    ON user_notifications (user_id) WHERE read_at IS NULL;

-- Стартовый каталог услуг для интерфейса
INSERT INTO additional_services (
    service_key,
    name_ru, name_tj, name_uz,
    description_ru, description_tj, description_uz,
    pricing_note_ru, pricing_note_tj, pricing_note_uz,
    base_price,
    insurance_percent,
    insurance_min_price
) VALUES
(
    'insurance',
    '🛡 Страховка', '🛡 Суғурта', '🛡 Суғурта',
    'Страхование товара по заявленной стоимости.',
    'Суғуртакунии мол аз рӯи арзиши эълоншуда.',
    'Товарни эълон қилинган қиймат бўйича суғурта қилиш.',
    '2% от стоимости, минимум 30 сомони.',
    '2% аз арзиш, ҳадди ақал 30 сомонӣ.',
    'Қийматдан 2%, камида 30 сомони.',
    30, 2, 30
),
(
    'repack',
    '📦 Переупаковка', '📦 Бастабандии дубора', '📦 Қайта қадоқлаш',
    'Усиление упаковки для безопасной доставки.',
    'Мустаҳкам кардани бастабандӣ барои интиқоли бехатар.',
    'Хавфсиз етказиш учун қадоқни мустаҳкамлаш.',
    'От 25 сомони, зависит от объема работ.',
    'Аз 25 сомонӣ, аз ҳаҷми кор вобаста аст.',
    '25 сомонидан бошлаб, иш ҳажмига боғлиқ.',
    25, NULL, NULL
),
(
    'inspection_match',
    '🔍 Проверка соответствия', '🔍 Санҷиши мувофиқат', '🔍 Мосликни текшириш',
    'Проверим модель, цвет и комплектность.',
    'Модел, ранг ва комплектро месанҷем.',
    'Модель, ранг ва комплектацияни текширамиз.',
    '35 сомони за 1 товар (+15 за каждый следующий).',
    '35 сомонӣ барои 1 мол (+15 барои ҳар яки дигар).',
    '1 товар учун 35 сомони (+кейингисига +15).',
    35, NULL, NULL
),
(
    'inspection_work',
    '⚙️ Проверка работоспособности', '⚙️ Санҷиши коршоямӣ', '⚙️ Ишлашини текшириш',
    'Базовый запуск и фото/видео-отчет по проверке.',
    'Санҷиши ибтидоӣ ва ҳисоботи фото/видео.',
    'Базавий текширув ва фото/видео ҳисобот.',
    'От 50 сомони, зависит от типа техники.',
    'Аз 50 сомонӣ, аз намуди техника вобаста аст.',
    '50 сомонидан бошлаб, техника турига боғлиқ.',
    50, NULL, NULL
)
ON CONFLICT (service_key) DO NOTHING;
