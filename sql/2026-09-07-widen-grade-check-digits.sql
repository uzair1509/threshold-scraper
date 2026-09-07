-- Widen the CHECK constraint on component_thresholds.grade and
-- syllabus_thresholds.grade to permit the digit grades '9'..'1' used by
-- the 9-1-scale IGCSE syllabuses -- 28 of them as later confirmed
-- structurally (0970-0995 range, 7156/7159/7160/7164/7180/7184, and
-- 0772; see scraper/parse.py GRADES_NUMERIC and the note above it --
-- 0772 was found after this migration was written and is not derivable
-- from the code range alone), alongside the existing a*-g letter grades
-- (GRADES_WITH_STAR / _IGCSE_SYLLABUS_GRADES / _IGCSE_COMPONENT_GRADES
-- in the same module).
--
-- Without this, load_component_thresholds() / load_syllabus_thresholds()
-- fail on component_thresholds_grade_check the first time a numeric-scale
-- row is upserted, rolling back the whole batch.
--
-- Drops whatever CHECK constraint currently sits on each table's `grade`
-- column by looking it up in pg_constraint rather than assuming a name,
-- since only the component_thresholds one has actually been confirmed
-- (from the failing INSERT's error message); syllabus_thresholds is
-- inferred to have "the identical constraint" but its exact name hasn't
-- been observed.

do $$
declare
  target record;
  conname text;
begin
  for target in
    select unnest(array['component_thresholds', 'syllabus_thresholds']) as relname
  loop
    select con.conname into conname
    from pg_constraint con
    join pg_class rel on rel.oid = con.conrelid
    join pg_attribute att
      on att.attrelid = rel.oid and att.attnum = any(con.conkey)
    where rel.relname = target.relname
      and att.attname = 'grade'
      and con.contype = 'c';

    if conname is not null then
      execute format('alter table %I drop constraint %I', target.relname, conname);
    end if;
  end loop;
end $$;

alter table component_thresholds
  add constraint component_thresholds_grade_check
  check (grade in (
    'a*', 'a', 'b', 'c', 'd', 'e', 'f', 'g',
    '9', '8', '7', '6', '5', '4', '3', '2', '1'
  ));

alter table syllabus_thresholds
  add constraint syllabus_thresholds_grade_check
  check (grade in (
    'a*', 'a', 'b', 'c', 'd', 'e', 'f', 'g',
    '9', '8', '7', '6', '5', '4', '3', '2', '1'
  ));
