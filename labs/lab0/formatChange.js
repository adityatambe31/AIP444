function formatChange(cents) {
  const denominations = [
    { value: 100, singular: "dollar",  plural: "dollars"  },
    { value: 25,  singular: "quarter", plural: "quarters" },
    { value: 10,  singular: "dime",    plural: "dimes"    },
    { value: 5,   singular: "nickel",  plural: "nickels"  },
    { value: 1,   singular: "penny",   plural: "pennies"  },
  ];

  if (cents === 0) return "no change";

  const parts = [];

  for (const { value, singular, plural } of denominations) {
    const count = Math.floor(cents / value);
    cents %= value;

    if (count === 0) continue;

    const label = count === 1 ? singular : plural;
    parts.push(`${count} ${label}`);
  }

  if (parts.length === 1) return parts[0];

  const last = parts.pop();
  return parts.join(", ") + " and " + last;
}


// --- Test cases ---
console.log(formatChange(1));      // "1 penny"
console.log(formatChange(2));      // "2 pennies"
console.log(formatChange(15));     // "1 dime and 1 nickel"
console.log(formatChange(25));     // "1 quarter"
console.log(formatChange(50));     // "2 quarters"
console.log(formatChange(100));    // "1 dollar"
console.log(formatChange(141));    // "1 dollar, 1 quarter, 1 dime, 1 nickel and 1 penny"
console.log(formatChange(176));    // "1 dollar, 3 quarters and 1 penny"
console.log(formatChange(200));    // "2 dollars"
console.log(formatChange(300));    // "3 dollars"
console.log(formatChange(387));    // "3 dollars, 3 quarters, 1 dime and 2 pennies"
console.log(formatChange(115));    // "1 dollar, 1 dime and 1 nickel"
console.log(formatChange(101));    // "1 dollar and 1 penny"
console.log(formatChange(30));     // "1 quarter and 1 nickel"
console.log(formatChange(20));     // "2 dimes"
console.log(formatChange(0));      // "no change"
console.log(formatChange(100000)); // "1000 dollars"