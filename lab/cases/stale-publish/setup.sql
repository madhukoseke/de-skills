create table delivery(day date, total int);
insert into delivery values ('2026-03-02',10);
create table schedule as select date '2026-03-03' as run_day;
