mod models;
use std::thread;
use std::io;
use std::time::Duration;
use std::sync::{Arc, Mutex};
use models::{Course, Student};
fn main() {
    loop {//incomplete input handling, will be fixed in the next commit
    let mut input_text = String::new();
    io::stdin()
        .read_line(&mut input_text)
        .expect("failed to read from stdin");
    let trimmed = input_text.trim();
    match trimmed.parse::<i32>() {
        Ok(i) => println!("your integer input: {}", i),
        Err(..) => println!("input is not an integer: {}", trimmed),
        };
    }
     println!("Choose a course to enroll in (1-8):");
     println!("1. CS311 - APPLICATIONS DEVELOPMENT");
     println!("2. CS312 - WEB TECHNOLOGIES");   
     println!("3. CS313 - SOFTWARE ENGINEERING");
     println!("4. CS314 - SOCIAL AND PROFESSIONAL ISSUES IN INFORMATION TECHNOLOGY");
     println!("5. CS315 - TECHNOPRENEURSHIP");
     println!("6. CS316 - IT SECURITY MANAGEMENT");
     println!("7. CFE 105A - CICM IN ACTION: JUSTICE, PEACE, INTEGRITY OF CREATION, INDIGENOUS PEOPLES & INTERRELIGIOUS DIALOGUE");
     println!("8. IT222 - INTEGRATIVE TECHNOLOGIES");
    // These objects are not mut since the ownership will be moved to the Vector and the thread. The mutability will be handled in the thread.
    let course1 = Course::new("CS311".to_string(), "APPLICATIONS DEVELOPMENT".to_string(), 3);
    let course2 = Course::new("CS312".to_string(), "WEB TECHNOLOGIES".to_string(), 1);
    let course3 = Course::new("CS313".to_string(), "SOFTWARE ENGINEERING".to_string(), 0);
    let course4 = Course::new("CS314".to_string(), "SOCIAL AND PROFESSIONAL ISSUES IN INFORMATION TECHNOLOGY".to_string(), 3);
    let course5 = Course::new("CS315".to_string(), "TECHNOPRENEURSHIP".to_string(), 2);
    let course6 = Course::new("CS316".to_string(), "IT SECURITY MANAGEMENT".to_string(), 1);
    let course7 = Course::new("CFE 105A".to_string(), "CICM IN ACTION: JUSTICE, PEACE, INTEGRITY OF CREATION, INDIGENOUS PEOPLES & INTERRELIGIOUS DIALOGUE".to_string(), 0);
    let course8 = Course::new("IT222".to_string(), "INTEGRATIVE TECHNOLOGIES".to_string(), 2);
    // Needs to be mutable since the slots will be decremented when a student is enrolled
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
    
    // Thread 1 Handles
    let courses_t1 = Arc::clone(&courses);
    let students_t1 = Arc::clone(&students);

    let handle1 = thread::spawn(move || loop {
        let student = match students_t1.lock().unwrap().pop() {
            Some(s) => s, // 55 - 57 are guided by AI
            None => break,
        };
        let result = courses_t1.lock().unwrap()[0].enroll_student(student);
        println!("Thread 1: {result}");
        thread::sleep(Duration::from_millis(10)); 
    });

    // Thread 2 Handles
    let courses_t2 = Arc::clone(&courses);
    let students_t2 = Arc::clone(&students);

    let handle2 = thread::spawn(move || loop {
        let student = match students_t2.lock().unwrap().pop() {
            Some(s) => s, // 69 - 71 are guided by AI
            None => break,
        };
        let result = courses_t2.lock().unwrap()[0].enroll_student(student);
        println!("Thread 2: {result}");
        thread::sleep(Duration::from_millis(10)); 
    });

    handle1.join().unwrap();
    handle2.join().unwrap();
}


