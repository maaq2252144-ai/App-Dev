mod models;
use models::{Course, Student,Type};
fn main() {
    let mut course1 = Course::new("CS311".to_string(), "APPLICATIONS DEVELOPMENT".to_string(), 3, Type::Specialized);
    //This part simply populates the datas needed


    // 1. Immutable borrow to check initial slots
    print_course_info(&course1); // Output: CS311: 3 total slots remaining

    // 2. Mutable borrow to add 5 emergency slots
    add_slots(&mut course1, 5); // Mutates course1.slots from 3 to 8

    // 3. Immutable borrow to verify expansion
    print_course_info(&course1); // Output: CS311: 8 total slots remaining
    
}
fn print_course_info(course: &Course) {
   println!("{}: {} available slots - Type: {}", course.course_id, course.slots, match course.enum_type {
            Type::Specialized => "Specialized",
            Type::General => "General",
        }
    );
}
fn add_slots(course: &mut Course, extra_slots: i32) {
    course.slots += extra_slots;
    println!("SUCCESS: Expanded {} slots by +{}.", course.course_id, extra_slots);
}
