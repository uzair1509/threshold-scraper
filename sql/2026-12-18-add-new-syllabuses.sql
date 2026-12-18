-- Syllabuses and components first seen in the M/J 2027 timetables (Cambridge
-- recoded Business Studies as 7081/0264/0774 and added 0266, 0479, 0716, 9866,
-- plus new 0523 variants 11-13 / 21-23). This is a RECORD of what was inserted on
-- 2026-12-18 by a one-off script; running it again is a no-op (ON CONFLICT DO NOTHING).
-- verified = false: max_raw_mark comes from each 2027 syllabus PDF's paper marks.
-- max_weighted_mark was copied from the matching sibling paper (7115/0450/0986)
-- where it had one, otherwise null.

insert into syllabuses (code, title, level) values ('7081', 'Business', 'O Level') on conflict (code) do nothing;
insert into syllabuses (code, title, level) values ('0264', 'Business', 'IGCSE') on conflict (code) do nothing;
insert into syllabuses (code, title, level) values ('0774', 'Business (9-1)', 'IGCSE') on conflict (code) do nothing;
insert into syllabuses (code, title, level) values ('0266', 'Psychology', 'IGCSE') on conflict (code) do nothing;
insert into syllabuses (code, title, level) values ('0479', 'Statistics', 'IGCSE') on conflict (code) do nothing;
insert into syllabuses (code, title, level) values ('0716', 'Japanese', 'IGCSE') on conflict (code) do nothing;
insert into syllabuses (code, title, level) values ('9866', 'Urdu Language and Literature', 'A Level') on conflict (code) do nothing;

insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('7081', '11', 1, 1, 'Paper 1 variant 1', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('7081', '12', 1, 2, 'Paper 1 variant 2', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('7081', '21', 2, 1, 'Paper 2 variant 1', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('7081', '22', 2, 2, 'Paper 2 variant 2', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0264', '11', 1, 1, 'Paper 1 variant 1', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0264', '12', 1, 2, 'Paper 1 variant 2', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0264', '13', 1, 3, 'Paper 1 variant 3', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0264', '21', 2, 1, 'Paper 2 variant 1', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0264', '22', 2, 2, 'Paper 2 variant 2', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0264', '23', 2, 3, 'Paper 2 variant 3', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0774', '11', 1, 1, 'Paper 1 variant 1', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0774', '21', 2, 1, 'Paper 2 variant 1', 80, 80, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0266', '11', 1, 1, 'Paper 1 variant 1', 90, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0266', '12', 1, 2, 'Paper 1 variant 2', 90, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0266', '21', 2, 1, 'Paper 2 variant 1', 80, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0266', '22', 2, 2, 'Paper 2 variant 2', 80, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0479', '12', 1, 2, 'Paper 1 variant 2', 100, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0479', '22', 2, 2, 'Paper 2 variant 2', 100, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0716', '01', 0, 1, '', 40, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0716', '02', 0, 2, '', 40, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0716', '04', 0, 4, '', 45, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('9866', '01', 0, 1, '', 40, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('9866', '02', 0, 2, '', 40, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('9866', '03', 0, 3, '', 40, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0523', '11', 1, 1, 'Paper 1 variant 1', 60, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0523', '12', 1, 2, 'Paper 1 variant 2', 60, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0523', '13', 1, 3, 'Paper 1 variant 3', 60, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0523', '21', 2, 1, 'Paper 2 variant 1', 30, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0523', '22', 2, 2, 'Paper 2 variant 2', 30, null, False) on conflict (syllabus_code, component_code) do nothing;
insert into components (syllabus_code, component_code, paper_number, variant, name, max_raw_mark, max_weighted_mark, verified) values ('0523', '23', 2, 3, 'Paper 2 variant 3', 30, null, False) on conflict (syllabus_code, component_code) do nothing;
