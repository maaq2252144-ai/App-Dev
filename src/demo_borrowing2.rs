fn main() {
    // Rule 1: Every value has one owner. 'original' owns the String.
    let original = String::from("Course Data");

    // Ownership Transfer: MOVE.
    // Ownership moves from 'original' to 'moved'.
    let moved = original; 

    // println!("{}", original); 
    // ^ Un-commenting the line above causes a compiler error: use of moved value.

    println!("Value accessed via new owner: {}", moved);
    
    // Rule 3: 'moved' goes out of scope here, and the value is automatically dropped.
}


struct Section {
    slots: u32,
}

// Read-Only Borrow: &Section.
fn print_report(section: &Section) {
    println!("Slots available: {}", section.slots);
}

// Mutable Borrow: &mut Section.
fn add_slots(section: &mut Section, extra: u32) {
    section.slots += extra;
}
// fn main() {
//     let mut my_section = Section { slots: 30 };

//     // Many Readers: Multiple immutable references allowed simultaneously.
//     let reader1 = &my_section;
//     let reader2 = &my_section;
//     print_report(reader1); 
//     print_report(reader2);
//     // reader1 and reader2 go out of scope, releasing the read-only borrow.

//     // One Writer: Only one mutable reference allowed at a time.
//     add_slots(&mut my_section, 5); 
    
//     print_report(&my_section);
// }

use std::sync::{Arc, Mutex};
use std::thread;



// fn main() {
//     // Shared slot counter initialized with 3 Open Slots.
//     // Arc shares ownership, Mutex ensures one writer at a time.
//     let course_slots = Arc::new(Mutex::new(3));
//     let mut thread_handles = vec![];

//     // Pipeline: 60 Students spawn threads to request enrollment.
//     for _student_id in 1..=60 {
//         let slots_clone = Arc::clone(&course_slots);

//         let handle = thread::spawn(move || {
//             // Acquire Lock.
//             let mut slots = slots_clone.lock().unwrap();

//             // Enroll or Waitlist logic.
//             if *slots > 0 {
//                 *slots -= 1; // Enrolled successfully
//             }
//             // Release Lock happens automatically when 'slots' goes out of scope.
//         });
        
//         thread_handles.push(handle);
//     }

//     // Wait for all student threads to finish.
//     for handle in thread_handles {
//         handle.join().unwrap();
//     }

//     // Final Output.
//     println!("Open slots left: {}", *course_slots.lock().unwrap());
// }