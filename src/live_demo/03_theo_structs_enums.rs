#![allow(dead_code)]
 
pub struct Student {
    pub id: i32,
    pub name: String,
    courses: Vec<String>,
}
 
impl Student {
    pub fn new(id: i32, name: String) -> Student {
        Student {
            id,
            name,
            courses: Vec::new(),
        }
    }
 
    pub fn add_course(&mut self, course_name: String) {
        self.courses.push(course_name);
    }
}
 
pub struct Course {
    pub course_id: String,
    pub course_name: String,
    pub slots: i32,
    pub students: Vec<i32>,
    pub enum_type: Type,
}
 
pub enum Type {
    Specialized,
    General,
}
 
impl Course {
    pub fn new(course_id: String, course_name: String, slots: i32, enum_type: Type) -> Course {
        Course {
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
        } else if self.slots > 0 {
            student.add_course(self.course_name.clone());
            self.students.push(student.id);
            self.slots -= 1;
            return format!("Student enrolled in course {} successfully.", self.course_id);
        } else {
            return format!("Course {} is full. Cannot enroll student.", self.course_id);
        }
    }
 
    pub fn check_slots(&self) -> i32 {
        self.slots
    }
}


 
fn main() {
    // CS312 has exactly ONE slot - the same contested course Macki's demo uses.
    let mut cs312 = Course::new(
        "CS312".to_string(),
        "WEB TECHNOLOGIES".to_string(),
        1,
        Type::Specialized,
    );
 
    let first = Student::new(2252001, "Theo".to_string());
    let second = Student::new(2252002, "Sean Carl".to_string());
 
    // One at a time: no threads yet, so nothing can go wrong.
    println!("Slots before: {}", cs312.check_slots());
    println!("{}", cs312.enroll_student(first));
    println!("Slots after:  {}", cs312.check_slots());
    println!("{}", cs312.enroll_student(second));
    println!("Slots final:  {}", cs312.check_slots());
}