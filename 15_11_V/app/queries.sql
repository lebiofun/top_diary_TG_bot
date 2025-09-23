CREATE DATABASE for_college;
USE for_college;
CREATE TABLE schedule_bot_users (
    id SERIAL PRIMARY KEY,
    login VARCHAR TEXT,
    password VARCHAR TEXT,
    telegramid BIGINT,
    notification BOOLEAN,
    theme INTEGER DEFAULT 4
);
