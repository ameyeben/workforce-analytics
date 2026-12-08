CREATE TABLE industry (
    industry_id INTEGER GENERATED ALWAYS AS IDENTITY, -- instruction to generate unique identifier automatically
    industry_code VARCHAR(32) NOT NULL,
    industry_name VARCHAR(255) NOT NULL,

    PRIMARY KEY (industry_id),
    UNIQUE (industry_code)
);

CREATE TABLE occupation (
    occupation_id INTEGER GENERATED ALWAYS AS IDENTITY,
    occupation_code VARCHAR(32) NOT NULL,
    occupation_name VARCHAR(255) NOT NULL,

    PRIMARY KEY (occupation_id),
    UNIQUE(occupation_code)
);

CREATE TABLE geography (
    geography_id INTEGER GENERATED ALWAYS AS IDENTITY,
    geography_code VARCHAR(32) NOT NULL,
    geography_name VARCHAR(255) NOT NULL,
    geography_type VARCHAR(32) NOT NULL,

    PRIMARY KEY (geography_id),
    UNIQUE (geography_code, geography_type)
);

CREATE TABLE time_period (
    period_id INTEGER GENERATED ALWAYS AS IDENTITY,
    year SMALLINT NOT NULL,
    month SMALLINT,
    frequency VARCHAR(16) NOT NULL,

    PRIMARY KEY (period_id),

    UNIQUE NULLS NOT DISTINCT (year, month, frequency),

    CHECK (year > 0),
    CHECK (month BETWEEN 1 AND 12),
    CHECK (frequency IN ('annual', 'monthly')),

    CHECK (
        (frequency = 'annual' AND month IS NULL)
        OR
        (frequency = 'monthly' AND month IS NOT NULL)
    )
);

-- stores total employment estimates by industry
-- geography and reporting period

CREATE TABLE employment_record (
    industry_id INTEGER NOT NULL,
    geography_id INTEGER NOT NULL,
    period_id INTEGER NOT NULL,
    employment_count NUMERIC NOT NULL,

    -- composite primary key
    PRIMARY KEY (industry_id, geography_id, period_id),

    -- FK relationships
    FOREIGN KEY (industry_id)
        REFERENCES industry (industry_id),

    FOREIGN KEY (geography_id)
        REFERENCES geography (geography_id),

    FOREIGN KEY (period_id)
        REFERENCES time_period (period_id),

    -- prevent negative employment counts
    CHECK (employment_count >= 0)
);

-- stores employment estimates by occupation, industry, geography, and reporting period

CREATE TABLE occupation_employment (
    occupation_id INTEGER NOT NULL,
    industry_id INTEGER NOT NULL,
    geography_id INTEGER NOT NULL,
    period_id INTEGER NOT NULL,
    count NUMERIC NOT NULL,

    -- composite pk
    PRIMARY KEY (
        occupation_id,
        industry_id,
        geography_id,
        period_id
    ),

    -- fk relationships
    FOREIGN KEY (occupation_id)
        REFERENCES occupation (occupation_id),

    FOREIGN KEY (industry_id)
        REFERENCES industry (industry_id),

    FOREIGN KEY (geography_id)
        REFERENCES geography (geography_id),

    FOREIGN KEY (period_id)
        REFERENCES time_period (period_id),

    -- prevent negative occupation counts
    CHECK (count >= 0)
);

-- stores average annual wages in usd by industry, occupation, geography,
-- and reporting period

CREATE TABLE wage_record (
    industry_id INTEGER NOT NULL,
    occupation_id INTEGER NOT NULL,
    geography_id INTEGER NOT NULL,
    period_id INTEGER NOT NULL,
    wage_value NUMERIC(14, 2) NOT NULL,

    -- composite pk
    PRIMARY KEY (
        industry_id,
        occupation_id,
        geography_id,
        period_id
    ),

    -- fk relationships
    FOREIGN KEY (industry_id)
        REFERENCES industry (industry_id),

    FOREIGN KEY (occupation_id)
        REFERENCES occupation (occupation_id),

    FOREIGN KEY (geography_id)
        REFERENCES geography (geography_id),

    FOREIGN KEY (period_id)
        REFERENCES time_period (period_id),

    -- prevent negative wage values
    CHECK (wage_value >= 0)
);
