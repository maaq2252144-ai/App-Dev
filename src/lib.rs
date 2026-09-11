mod models;
use std::thread;
use std::time::Duration;
use std::sync::{Arc, Mutex};
use models::{Course, Student};
fn main() {
    // These objects are not mut since the ownership will be moved to the Vector and the thread. The mutability will be handled in the thread.
    let course1 = Course::new("CS311".to_string(), "APPLICATIONS DEVELOPMENT".to_string(), 3);
    let course2 = Course::new("CS312".to_string(), "WEB TECHNOLOGIES".to_string(), 1);
    let course3 = Course::new("CS313".to_string(), "SOFTWARE ENGINEERING".to_string(), 0);
    let course4 = Course::new("CS314".to_string(), "SOCIAL AND PROFESSIONAL ISSUES IN INFORMATION TECHNOLOGY".to_string(), 3);
    let course5 = Course::new("CS315".to_string(), "TECHNOPRENEURSHIP".to_string(), 2);
    let course6 = Course::new("CS316".to_string(), "IT SECURITY MANAGEMENT".to_string(), 1);
    let course7 = Course::new("CFE 105A".to_string(), "CICM IN ACTION: JUSTICE, PEACE, INTEGRITY OF CREATION, INDIGENOUS PEOPLES & INTERRELIGIOUS DIALOGUE".to_string(), 0);
    // Needs to be mutable since the slots will be decremented when a student is enrolled
    let course8 = Course::new("IT222".to_string(), "INTEGRATIVE TECHNOLOGIES".to_string(), 2);
    let mut courses = Arc::new(Mutex::new(vec![course1, course2, course3, course4, course5, course6, course7, course8]));
    let student1 = Student::new(2252000, "Macki Alecxi".to_string());
    let student2 = Student::new(2252001, "Theo".to_string());
    let student3 = Student::new(2252002, "Sean Carl,".to_string());
    let student4 = Student::new(2252003, "John Ever".to_string());
    let student5 = Student::new(2252004, "Asher".to_string());
    let student6 = Student::new(2252005, "General Radahn".to_string());
    let student7 = Student::new(2252006, "James".to_string());
    let students = Arc::new(Mutex::new(vec![student1, student2, student3, student4, student5, student6, student7]));
    //This part simply populates the datas needed
    let courses_t1 = Arc::clone(&courses);
    let students_t1 = Arc::clone(&students);
    let handle =thread::spawn(move|| {
        //the move keyword is used to transfer the ownership of the variables from the main thread to the spawned thread. and inherits the mut of the original vector.
        let mut students_guard = students_t1.lock().unwrap();
        for student  in students_guard.drain(..){
            let mut courses_guard = courses_t1.lock().unwrap();
            let result = courses_guard[0].enroll_student(student);
            println!("Enrollment result from thread1: {}", result);
            thread::sleep(Duration::from_millis(1));
        }
         
    });
   let mut students_guard = students.lock().unwrap();
    for student in students_guard.drain(..) {
        let mut courses_guard = courses.lock().unwrap();
        let result = courses_guard[0].enroll_student(student);
        println!("Enrollment result from main thread 2: {}", result);
        thread::sleep(Duration::from_millis(1));
    }
         

      handle.join().unwrap();
}


