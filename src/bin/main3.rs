// Theo struct and enum
pub struct Course{
    pub course_id: String,
    pub course_name: String,
    pub slots: i32,
    pub students: Vec<i32>,
}
enum Type {
    Specialized,
    General,
}

fn main () {



}

// impl blocks and conditionals

impl Course{
    pub fn new(course_id:String, course_name:String, slots:i32) -> Course{
        Course{
            course_id,
            course_name,
            slots,
            students: Vec::new(),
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
