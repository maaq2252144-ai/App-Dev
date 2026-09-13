pub struct Student{
    pub id: i32,
    pub name:String,
    courses: Vec<String>,
}
impl Student{
     pub fn new(id:i32, name:String) -> Student{
        Student{
            id,
            name,
            courses: Vec::new(),
        }
    }
    pub fn add_course(&mut self, course_name: String) {
        self.courses.push(course_name);
    }
}
pub struct Course{
    pub course_id: String,
    pub course_name: String,
    pub slots: i32,
    pub students: Vec<i32>,
    pub enum_type: Type,
}
pub enum Type{ 
    Specialized,
    General,
}

impl Course{
    pub fn new(course_id:String, course_name:String, slots:i32, enum_type: Type) -> Course{
        Course{
            course_id,
            course_name,
            slots,
            students: Vec::new(),
            enum_type,
        }
    }
    pub fn enroll_student(&mut self, mut student: Student) -> String {
         if self.students.contains(&student.id) {
            return format!("Student is already enrolled in course {}.", self.course_id);
        } 
        else if self.slots > 0 {
            student.add_course(self.course_name.clone());
            self.students.push(student.id);
            self.slots -= 1; 
            return format!("Student enrolled in course {} successfully.", self.course_id);
        } 
        else {
            return format!("Course {} is full. Cannot enroll student.", self.course_id);
        }
    }
    pub fn check_slots(&self) -> i32 {
        self.slots
    }

}
