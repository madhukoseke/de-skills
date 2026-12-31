create table customers(id int, name varchar, seq int, is_deleted boolean);
insert into customers values (1,'Ada',1,false),(2,'Ben',4,false);
create table changes(id int, name varchar, seq int, op varchar);
insert into changes values (1,null,3,'D');
