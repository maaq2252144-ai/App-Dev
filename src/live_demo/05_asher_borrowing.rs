#[path = "03_theo_model.rs"]
mod models;
use models::{Course, Student, Type};

//read only borrow(&) data that can only be looked at.

fn print_course_info(course: &Course) {
     println!("{}: {} available slots - Type: {}", course.course_id, course.slots,
         match course.enum_type {
             Type::Specialized => "Specialized",
             Type::General => "General",
     	}
 	);
 }
  
 //mutable borrows are (&mut). Which have exclusive rights to change data. Which rust does to guarantee that no one else is reading or writing to this data. 

 fn add_slots(course: &mut Course, extra_slots: i32) {
     course.slots += extra_slots;
     println!("SUCCESS: Expanded {} slots by +{}.", course.course_id, extra_slots);
 }
 
  //in ‘MUT’ the variable should be declared. allowing mutable borrowing later on (&mut)
 fn main() {
 	let mut course1 = Course::new("CS311".to_string(),
         "APPLICATIONS DEVELOPMENT".to_string(), 3, Type::Specialized);
  
// FOR SEQUENTIAL BORROWING, these borrows dont violate the “ MANY READERS or ONE WRITER RULE” because they happen after one another.

     print_course_info(&course1);      // read-only borrow
     add_slots(&mut course1, 5);       // mutable borrow
     print_course_info(&course1);      // read-only borrow again
 }
