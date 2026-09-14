#[path = "03_theo_structs_enums.rs"]
mod models;
use models::{Course, Student, Type};
fn print_course_info(course: &Course) {
     println!("{}: {} available slots - Type: {}", course.course_id, course.slots,
         match course.enum_type {
             Type::Specialized => "Specialized",
             Type::General => "General",
     	}
 	);
 }
  
 fn add_slots(course: &mut Course, extra_slots: i32) {
     course.slots += extra_slots;
     println!("SUCCESS: Expanded {} slots by +{}.", course.course_id, extra_slots);
 }
  
 fn main() {
 	let mut course1 = Course::new("CS311".to_string(),
         "APPLICATIONS DEVELOPMENT".to_string(), 3, Type::Specialized);
  
     print_course_info(&course1);      // read-only borrow
     add_slots(&mut course1, 5);       // mutable borrow
     print_course_info(&course1);      // read-only borrow again
 }
