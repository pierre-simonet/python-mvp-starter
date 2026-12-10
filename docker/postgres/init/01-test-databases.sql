-- Runs once, when the volume is created: one database for the integration tests (pytest) and
-- one for the browser e2e tests (Playwright), so both can run at the same time.
-- Extensions are enabled by the migrations, not here, so they stay reproducible elsewhere.
CREATE DATABASE app_test OWNER app;
CREATE DATABASE app_e2e OWNER app;
