mod models;
use std::thread;
use std::io;
use std::time::Duration;
use std::sync::{Arc, Mutex};
use models::{Course, Student,Type};
fn main() {
    // Shared slot counter initialized with 3 Open Slots.
    // Arc shares ownership, Mutex ensures one writer at a time.
    let course_slots = Arc::new(Mutex::new(3));
    let mut thread_handles = vec![];

    // Pipeline: 60 Students spawn threads to request enrollment.
    for _student_id in 1..=60 {
        let slots_clone = Arc::clone(&course_slots);

        let handle = thread::spawn(move || {
            // Acquire Lock.
            let mut slots = slots_clone.lock().unwrap();

            // Enroll or Waitlist logic.
            if *slots > 0 {
                *slots -= 1; // Enrolled successfully
            }
            // Release Lock happens automatically when 'slots' goes out of scope.
        });
        
        thread_handles.push(handle);
    }

    // Wait for all student threads to finish.
    for handle in thread_handles {
        handle.join().unwrap();
    }

    // Final Output.
    println!("Open slots left: {}", *course_slots.lock().unwrap());
}