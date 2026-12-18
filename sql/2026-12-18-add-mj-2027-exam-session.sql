-- Add the M/J 2027 exam session.
--
-- Cambridge published the June 2027 timetables (zones 1-6 + UK) but
-- exam_sessions stops at O/N 2026 / F/M 2026 (M/J 2026 is id 34). Without
-- this row, scraper.load_timetables skips every M/J 2027 zone with
-- "no such session" and writes nothing.
--
-- Only M/J 2027 is added. F/M 2027 has no published timetable yet (the
-- only "March 2027" PDF on the index is the Checkpoint timetable, which is
-- a different product), and O/N 2027 does not exist yet. Add those in
-- their own migrations when there is something to load against them.
--
-- Idempotent: the NOT EXISTS guard makes re-running a no-op, so this does
-- not depend on a UNIQUE (series, year) constraint being present (the
-- constraint's existence has not been confirmed from the repo -- the
-- table definition is not in sql/).
--
-- ASSUMPTION: exam_sessions.id has a default (identity/serial). Every
-- existing row's id is sequential (3 per year from 1), which is consistent
-- with that, but the column definition has not been observed. If it has no
-- default this fails loudly with a NOT NULL violation on id, writing
-- nothing -- it cannot insert a wrong row.

insert into exam_sessions (series, year)
select 'M/J', 2027
where not exists (
  select 1 from exam_sessions where series = 'M/J' and year = 2027
);
