create table history(id int, version int, status varchar);
insert into history values(1,1,'open'), (2,5,'open');
create table batch as select 1 as id, 2 as version, 'paid' as status;
