// Function to populate the dashboard with real data from MySQL
async function refreshDashboard() {
    try {
        // 1. Fetch data for Member ID 1 (your primary test user)
        const response = await fetch('http://127.0.0.1:5000/api/analytics/dashboard/1');
        const result = await response.json();

        if (result.success) {
            // 2. Update the total rewards and optimization rate boxes
            document.getElementById('totalEarned').textContent = `₹${result.statistics.total_earned}`;
            document.getElementById('totalMissed').textContent = `₹${result.statistics.total_missed}`;
            document.getElementById('optRate').textContent = `${result.statistics.optimization_rate}%`;

            // 3. Populate the Recent Activity table
            const table = document.getElementById('purchaseTable');
            // Reset the table first (keeping the header)
            table.innerHTML = `<tr><th>Merchant</th><th>Amount</th><th>Earned</th><th>Best Card</th></tr>`;
            
            // Loop through the "opportunities" data from the API
            result.opportunities.forEach(item => {
                let row = table.insertRow();
                row.innerHTML = `
                    <td>${item.merchant_name}</td>
                    <td>₹${item.purchase_amount}</td>
                    <td class="earned">₹${item.cashback_earned}</td>
                    <td>${item.should_use} <span class="missed">(Potential: +₹${item.missed_cashback})</span></td>
                `;
            });
        }
    } catch (err) {
        console.error("Dashboard failed to sync with backend:", err);
    }
}

// Execute the refresh logic automatically when the page is loaded
window.onload = refreshDashboard;
