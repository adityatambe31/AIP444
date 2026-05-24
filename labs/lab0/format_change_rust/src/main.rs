fn format_change(mut cents: u64) -> String {
    let denominations = [
        (100, "dollar",  "dollars"),
        (25,  "quarter", "quarters"),
        (10,  "dime",    "dimes"),
        (5,   "nickel",  "nickels"),
        (1,   "penny",   "pennies"),
    ];

    if cents == 0 {
        return "no change".to_string();
    }

    let mut parts: Vec<String> = Vec::new();

    for (value, singular, plural) in &denominations {
        let count = cents / value;
        cents %= value;
        if count == 0 {
            continue;
        }
        let label = if count == 1 { singular } else { plural };
        parts.push(format!("{} {}", count, label));
    }

    if parts.len() == 1 {
        return parts[0].clone();
    }

    let last = parts.pop().unwrap();
    format!("{} and {}", parts.join(", "), last)
}

fn main() {
    println!("{}", format_change(1));      // 1 penny
    println!("{}", format_change(2));      // 2 pennies
    println!("{}", format_change(15));     // 1 dime and 1 nickel
    println!("{}", format_change(25));     // 1 quarter
    println!("{}", format_change(50));     // 2 quarters
    println!("{}", format_change(100));    // 1 dollar
    println!("{}", format_change(141));    // 1 dollar, 1 quarter, 1 dime, 1 nickel and 1 penny
    println!("{}", format_change(176));    // 1 dollar, 3 quarters and 1 penny
    println!("{}", format_change(200));    // 2 dollars
    println!("{}", format_change(300));    // 3 dollars
    println!("{}", format_change(387));    // 3 dollars, 3 quarters, 1 dime and 2 pennies
    println!("{}", format_change(115));    // 1 dollar, 1 dime and 1 nickel
    println!("{}", format_change(101));    // 1 dollar and 1 penny
    println!("{}", format_change(30));     // 1 quarter and 1 nickel
    println!("{}", format_change(20));     // 2 dimes
    println!("{}", format_change(0));      // no change
    println!("{}", format_change(100000)); // 1000 dollars
}