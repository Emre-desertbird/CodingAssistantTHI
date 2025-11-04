// Example JavaScript file with issues
function calculateTotal(items) {
    let total = 0
    for (let j = 0; j < items.length; j++) {
        total += items[j].price * items[j].quantity
    }
    
    // Missing error handling
    // No validation for items parameter
    
    return total
}

// Unused function
function unusedHelper() {
    console.log("This is never called")
}