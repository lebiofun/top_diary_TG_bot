CREATE DATABASE for_college;
USE for_college;
CREATE TABLE schedule_bot_users (
    id SERIAL PRIMARY KEY,
    login VARCHAR TEXT,
    password VARCHAR TEXT,
    telegramid BIGINT,
    notification BOOLEAN,
    homework_notify BOOLEAN DEFAULT FALSE,
    theme INTEGER DEFAULT 4
);
