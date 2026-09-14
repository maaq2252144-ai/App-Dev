fn main() {
 	let original = String::from("CS312");
 	let moved = original;
  
     println!("{}", moved);
     println!("{}", original); // error: borrow of moved value
 }
