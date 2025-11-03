// Example JavaScript file with issues
function calculateTotal(items) {
    let total = 0
    for (let i = 0; i < items.length; i++) {
        total += items[i].price * items[i].quantity
    }
    
    // Missing error handling
    // No validation for items parameter
    
    return total
}

// Unused function
function unusedHelper() {
    console.log("This is never called")
}