fn main() {
 	let input = "45";
 	match input.parse::<u32>() {
     	Ok(slots) => println!("Section opened with {} slots", slots),
         Err(e) => eprintln!("Error: {}", e),
 	}
 }
