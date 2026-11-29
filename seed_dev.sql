-- Fake data for the local dev database (kjaymiller_dev).
-- Load with: psql "postgres://localhost:5432/kjaymiller_dev" -f seed_dev.sql
-- Safe to re-run: truncates and re-inserts everything.

BEGIN;

TRUNCATE blog_tags, notes_tags, microblog_tags, blog, notes, microblog, tags, conferences RESTART IDENTITY CASCADE;

-- Columns present in production but missing from the schema.sql dump
ALTER TABLE blog     ADD COLUMN IF NOT EXISTS draft boolean NOT NULL DEFAULT false;
ALTER TABLE notes    ADD COLUMN IF NOT EXISTS draft boolean NOT NULL DEFAULT false;
ALTER TABLE microblog ADD COLUMN IF NOT EXISTS draft boolean NOT NULL DEFAULT false;
ALTER TABLE blog     ADD COLUMN IF NOT EXISTS mastodon_url varchar(500), ADD COLUMN IF NOT EXISTS bluesky_url varchar(500), ADD COLUMN IF NOT EXISTS webmentions_count integer NOT NULL DEFAULT 0, ADD COLUMN IF NOT EXISTS webmentions_types jsonb;
ALTER TABLE notes    ADD COLUMN IF NOT EXISTS mastodon_url varchar(500), ADD COLUMN IF NOT EXISTS bluesky_url varchar(500), ADD COLUMN IF NOT EXISTS webmentions_count integer NOT NULL DEFAULT 0, ADD COLUMN IF NOT EXISTS webmentions_types jsonb;
ALTER TABLE microblog ADD COLUMN IF NOT EXISTS mastodon_url varchar(500), ADD COLUMN IF NOT EXISTS bluesky_url varchar(500), ADD COLUMN IF NOT EXISTS webmentions_count integer NOT NULL DEFAULT 0, ADD COLUMN IF NOT EXISTS webmentions_types jsonb;

INSERT INTO tags (name) VALUES
  ('python'), ('render-engine'), ('webdev'), ('postgres'), ('testing'), ('markdown');

INSERT INTO blog (slug, title, content, description, external_link, image_url, date, draft, mastodon_url, bluesky_url, webmentions_count, webmentions_types) VALUES
  (
    'hello-fake-database',
    'Hello, Fake Database',
    E'This post lives only in your **local dev database**.\n\n```python\nprint("hello from localhost:5432")\n```\n\nNothing here touches production.',
    'A sample post served from the local Postgres instance.',
    NULL,
    NULL,
    '2025-11-01 09:00:00',
    false,
    'https://mastodon.social/@kjaymiller/1',
    'https://bsky.app/profile/kjaymiller.com/post/1',
    2,
    '{"like": 1, "in-reply-to": 1}'::jsonb
  ),
  (
    'render-engine-tips',
    'Render Engine Tips & Tricks',
    E'A few things I wish I knew when starting with render-engine:\n\n- Collections keep content out of your routes\n- Postgres-backed collections scale with your site\n- Tags come along for free',
    'Collected tips for render-engine users.',
    NULL,
    NULL,
    '2025-10-15 12:30:00',
    false,
    NULL,
    NULL,
    0,
    NULL
  ),
  (
    'draft-in-progress',
    'This Draft Should Not Render',
    'The read queries filter on draft = FALSE, so this row should never appear in a build.',
    'Hidden draft.',
    NULL,
    NULL,
    '2025-11-20 08:00:00',
    true,
    NULL,
    NULL,
    0,
    NULL
  );

INSERT INTO blog_tags (blog_id, tag_id) VALUES (1, 1), (1, 4), (2, 2), (2, 3);

INSERT INTO notes (slug, title, content, description, date, draft) VALUES
  (
    'notes-to-self-2025',
    'Notes to Self, Vol. 3',
    E'Write the docs first.\n\nThen write the code.\n\nThen delete the docs and rewrite them.',
    'Shortform writing, straight from the database.',
    '2025-11-10 17:45:00',
    false
  ),
  (
    'local-dev-setup',
    'My Local Dev Setup',
    'Postgres on localhost, uv for dependencies, just for task running. That''s the whole stack.',
    'How the sausage gets made locally.',
    '2025-09-28 10:15:00',
    false
  );

INSERT INTO notes_tags (notes_id, tag_id) VALUES (1, 6), (2, 3), (2, 5);

INSERT INTO microblog (slug, content, external_link, date, draft, webmentions_count, webmentions_types) VALUES
  ('mb-first', 'First post from the **fake** microblog table!', NULL, '2025-11-18 14:00:00', false, 1, '{"like": 1}'::jsonb),
  ('mb-second', 'Testing hashtags work: #python #postgres', NULL, '2025-11-19 08:20:00', false, 0, NULL),
  ('mb-shared-tag', 'Sharing a tag with another table.', NULL, '2025-11-21 19:10:00', false, 0, NULL);

INSERT INTO microblog_tags (microblog_id, tag_id) VALUES (1, 1), (2, 1), (2, 4), (3, 6);

INSERT INTO conferences (name, date, location, latitude, longitude, url) VALUES
  ('PyCascades 2026',  '2026-03-22 09:00:00', 'Seattle, WA',     47.60620000, -122.33210000, 'https://www.pycascades.com'),
  ('PyCon US 2026',    '2026-05-13 09:00:00', 'Long Beach, CA',  33.77010000, -118.19370000, 'https://us.pycon.org'),
  ('DjangoCon US 2025','2025-09-08 09:00:00', 'Chicago, IL',     41.87810000,  -87.62980000, 'https://2025.djangocon.us');

COMMIT;
