create table published(day int,id int,amount int);
insert into published values(1,1,9),(2,2,2),(2,3,3),(3,4,10);
create table corrections as select 2 as day, 2 as id, 12 as amount;
