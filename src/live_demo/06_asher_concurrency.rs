use std::sync::{Arc, Mutex};
 use std::thread;
  
 fn main() {
 	let open_slots = Arc::new(Mutex::new(45));
 	let mut handles = Vec::new();
  
 	for _ in 0..60 {
         let open_slots = Arc::clone(&open_slots);
         handles.push(thread::spawn(move || {
             let mut slots = open_slots.lock().unwrap();
             if *slots > 0 {
                 *slots -= 1;
             }
         }));
 	}
  
 	for handle in handles {
         handle.join().unwrap();
 	}
  
     println!("Open slots left: {}", *open_slots.lock().unwrap());
 }
