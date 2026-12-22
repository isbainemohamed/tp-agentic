CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT, track TEXT);
CREATE TABLE grades (student_id INTEGER, course TEXT, grade REAL);
INSERT INTO students VALUES (1,'Amina Benali','Data Science'),(2,'Lucas Martin','AI Engineering'),
 (3,'Sofia Rossi','Data Science'),(4,'Yassine El Idrissi','AI Engineering'),(5,'Emma Dubois','Robotics');
INSERT INTO grades VALUES
 (1,'Machine Learning',16.5),(1,'Deep Learning',17),(1,'Agentic AI',18),
 (2,'Machine Learning',14),(2,'Deep Learning',15.5),(2,'Agentic AI',19),
 (3,'Machine Learning',13),(3,'Deep Learning',12.5),(3,'Agentic AI',15),
 (4,'Machine Learning',15),(4,'Deep Learning',16),(4,'Agentic AI',17.5),
 (5,'Machine Learning',11),(5,'Deep Learning',12),(5,'Agentic AI',14);
