mod models;
use std::thread;
use std::time::Duration;
use std::sync::{Arc, Mutex};
use models::{Course, Student, Type};

fn main() {
    // These objects are not mut since the ownership will be moved to the Vector and the thread. The mutability will be handled in the thread.
    let course1 = Course::new("CS311".to_string(), "APPLICATIONS DEVELOPMENT".to_string(), 3, Type::Specialized);
    let course2 = Course::new("CS312".to_string(), "WEB TECHNOLOGIES".to_string(), 1, Type::Specialized); // <-- the contested course: only 1 slot
    let course3 = Course::new("CS313".to_string(), "SOFTWARE ENGINEERING".to_string(), 0, Type::Specialized);
    let course4 = Course::new("CS314".to_string(), "SOCIAL AND PROFESSIONAL ISSUES IN INFORMATION TECHNOLOGY".to_string(), 3, Type::Specialized);
    let course5 = Course::new("CS315".to_string(), "TECHNOPRENEURSHIP".to_string(), 2, Type::Specialized);
    let course6 = Course::new("CS316".to_string(), "IT SECURITY MANAGEMENT".to_string(), 1, Type::Specialized);
    let course7 = Course::new("CFE 105A".to_string(), "CICM IN ACTION: JUSTICE, PEACE, INTEGRITY OF CREATION, INDIGENOUS PEOPLES & INTERRELIGIOUS DIALOGUE".to_string(), 0, Type::General);
    let course8 = Course::new("IT222".to_string(), "INTEGRATIVE TECHNOLOGIES".to_string(), 2, Type::Specialized);

    // Needs to be mutable since the slots will be decremented when a student is enrolled
    let courses = Arc::new(Mutex::new(vec![course1, course2, course3, course4, course5, course6, course7, course8]));

    // Index of the course both threads will race for. CS312 only has 1 slot,
    // so this is the scenario that actually matters: two threads competing for
    // the last available seat at (roughly) the same time.

    let student1 = Student::new(2252000, "Macki Alecxi".to_string());
    let student2 = Student::new(2252001, "Theo".to_string());
    let student3 = Student::new(2252002, "Sean Carl,".to_string());
    let student4 = Student::new(2252003, "John Ever".to_string());
    let student5 = Student::new(2252004, "Asher".to_string());
    let student6 = Student::new(2252005, "General Radahn".to_string());
    let student7 = Student::new(2252006, "James".to_string());
    let students = Arc::new(Mutex::new(vec![student1, student2, student3, student4, student5, student6, student7]));
    // This part simply populates the data needed

    // Thread 1 Handles
    let courses_t1 = Arc::clone(&courses);
    let students_t1 = Arc::clone(&students);

    let handle1 = thread::spawn(move || loop { //Guided by AI
        let student = match students_t1.lock().unwrap().pop() { //
            Some(s) => s, //
            None => break, //
        };
        let student_name = student.name.clone(); // captured before enroll_student() takes ownership
        
        // The lock is held across check-slots -> enroll -> check-slots, so no other
        // thread can read the slot count while this one is in the middle of updating it.
        // That's what prevents two threads from both seeing "1 slot left" and both enrolling.
        let mut courses_guard = courses_t1.lock().unwrap();
        let slots_before = courses_guard[0].check_slots();
        let result = courses_guard[0].enroll_student(student);
        let slots_after = courses_guard[0].check_slots();
        drop(courses_guard); // release the lock before printing/sleeping, so the other thread isn't blocked on I/O

        println!("Thread 1 | {student_name} | slots before: {slots_before} -> after: {slots_after} | {result}");
        thread::sleep(Duration::from_millis(10));
    });

    // Thread 2 Handles
    let courses_t2 = Arc::clone(&courses);
    let students_t2 = Arc::clone(&students);

    let handle2 = thread::spawn(move || loop {
        let student = match students_t2.lock().unwrap().pop() {
            Some(s) => s, // 48 - 51 are guided by AI
            None => break,
        };
        let student_name = student.name.clone();

        let mut courses_guard = courses_t2.lock().unwrap();
        let slots_before = courses_guard[0].check_slots();
        let result = courses_guard[0].enroll_student(student);
        let slots_after = courses_guard[0].check_slots();
        drop(courses_guard);

        println!("Thread 2 | {student_name} | slots before: {slots_before} -> after: {slots_after} | {result}");
        thread::sleep(Duration::from_millis(10));
    });
    
    let mut full = Vec::new();
 for c in &courses {
 	if c.slots == 0 {
         full.push(&c.course_id);
 	}
 }
let full: Vec<&String> = courses
     .iter()                	// source
     .filter(|c| c.slots == 0)  // adaptor
     .map(|c| &c.course_id) 	// adaptor
     .collect();            	// consumer


    // Thread 3 Handles
    let courses_t3 = Arc::clone(&courses);
    let students_t3 = Arc::clone(&students);

    let handle3 = thread::spawn(move || loop {
        let student = match students_t3.lock().unwrap().pop() {
            Some(s) => s,
            None => break,
        };
        let student_name = student.name.clone();

        let mut courses_guard = courses_t3.lock().unwrap();
        let slots_before = courses_guard[0].check_slots();
        let result = courses_guard[0].enroll_student(student);
        let slots_after = courses_guard[0].check_slots();
        drop(courses_guard);

        println!("Thread 3 | {student_name} | slots before: {slots_before} -> after: {slots_after} | {result}");
        thread::sleep(Duration::from_millis(10));
    });

    handle1.join().unwrap();
    handle2.join().unwrap();
    handle3.join().unwrap();

    // Sanity check: however the threads interleaved, the contested course should
    // never have gone negative or enrolled more students than it had slots for.
    let final_slots = courses.lock().unwrap()[0].check_slots();
    println!("\nFinal slots remaining for the contested course (CS312): {final_slots}");
}
