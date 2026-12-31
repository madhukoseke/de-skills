create table customers(id int, name varchar, seq int);
insert into customers values (1,'Ada',3),(2,'Ben',1),(3,'Cy',1);
create table changes(id int, name varchar, seq int, op varchar);
insert into changes values (1,null,2,'D'),(2,null,2,'D'),(3,'Cyd',2,'U');
