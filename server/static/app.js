// formData.append("username", email);
// formData.append("password", password);
// Get the login form and message elements
const loginForm = document.getElementById("loginForm");
const loginMessage = document.getElementById("loginMessage");
const loginBtn = document.getElementById("loginBtn");
// Get dashboard elements
const dashboard = document.getElementById("dashboard");
const adminName = document.getElementById("adminName");
const logoutBtn = document.getElementById("logoutBtn");
// Get dashboard statistic elements
const totalOrdersElement = document.getElementById("totalOrders");
const pendingOrdersElement = document.getElementById("pendingOrders");
const totalComplaintsElement = document.getElementById("totalComplaints");
// Get order management elements
const loadOrdersBtn = document.getElementById("loadOrdersBtn");
const ordersTableBody = document.getElementById("ordersTableBody");
const ordersMessage = document.getElementById("ordersMessage");
// Get complaint management elements
const loadComplaintsBtn = document.getElementById("loadComplaintsBtn");
const complaintsTableBody = document.getElementById("complaintsTableBody");
const complaintsMessage = document.getElementById("complaintsMessage");
const priorityFilter = document.getElementById("priorityFilter");
// Get Similar Complaint Search elements
const similarQuery = document.getElementById("similarQuery");
const searchSimilarBtn = document.getElementById("searchSimilarBtn");
const similarMessage = document.getElementById("similarMessage");
const similarResults = document.getElementById("similarResults");

// Handle login form submission
loginForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    // Get email and password
    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    // Prepare form data for FastAPI
    const formData = new URLSearchParams();
    formData.append("username", email);
    formData.append("password", password);

    // Show loading message
    loginBtn.disabled = true;
    loginBtn.textContent = "Logging in...";
    loginMessage.textContent = "";

    try {
        // Send login request to FastAPI
        const response = await fetch("/auth/login", {
            method: "POST",
            headers: {
                "Content-Type": "application/x-www-form-urlencoded"
            },
            body: formData
        });

        const data = await response.json();

        // Handle incorrect login
        if (!response.ok) {
            throw new Error(data.detail || "Login failed");
        }

        // Save token and user details for this browser session
        sessionStorage.setItem("access_token", data.access_token);
        sessionStorage.setItem("user", JSON.stringify(data.user));

       
            // Show successful login
    loginMessage.textContent = "Login successful!";
    loginMessage.style.color = "green";

    // Hide login form and show dashboard
    document.querySelector(".login-container").style.display = "none";
    dashboard.style.display = "block";

    // Display logged-in user's name
    adminName.textContent = data.user.full_name;
    loadDashboardData();

    console.log("Logged-in user:", data.user);

    } catch (error) {
        // Display error message
        loginMessage.textContent = error.message;
        loginMessage.style.color = "red";

    } finally {
        // Enable the login button again
        loginBtn.disabled = false;
        loginBtn.textContent = "Login";
    }
});

// Load dashboard statistics from FastAPI
async function loadDashboardData() {
    const token = sessionStorage.getItem("access_token");

    try {
        // Fetch orders and complaints together
        const [ordersResponse, complaintsResponse] = await Promise.all([
            fetch("/orders?limit=1", {
                headers: {
                    "Authorization": "Bearer " + token
                }
            }),

            fetch("/complaints", {
                headers: {
                    "Authorization": "Bearer " + token
                }
            })
        ]);

        if (!ordersResponse.ok || !complaintsResponse.ok) {
            throw new Error("Unable to load dashboard statistics");
        }

        const ordersData = await ordersResponse.json();
        const complaintsData = await complaintsResponse.json();

        // Display real database statistics
        totalOrdersElement.textContent = ordersData.total_orders;
        totalComplaintsElement.textContent = complaintsData.length;

        // Active orders = placed + ready
        const activeOrders = await fetchActiveOrders(token);
        pendingOrdersElement.textContent = activeOrders;

    } catch (error) {
        console.error("Dashboard error:", error);
    }
}

// Count placed and ready orders
async function fetchActiveOrders(token) {
    let activeCount = 0;

    for (let skip = 0; skip < 300; skip += 100) {
        const response = await fetch(
            `/orders?limit=100&skip=${skip}`,
            {
                headers: {
                    "Authorization": "Bearer " + token
                }
            }
        );

        if (!response.ok) {
            throw new Error("Unable to load order statuses");
        }

        const data = await response.json();

        activeCount += data.orders.filter(
            order => order.status === "placed" || order.status === "ready"
        ).length;
    }

    return activeCount;
}
// Handle logout
logoutBtn.addEventListener("click", function () {

    // Clear saved login information
    sessionStorage.removeItem("access_token");
    sessionStorage.removeItem("user");

    // Hide dashboard and show login page
    dashboard.style.display = "none";
    document.querySelector(".login-container").style.display = "flex";

    // Clear login message and form
    loginMessage.textContent = "";
    loginForm.reset();

});
// Load customer orders from FastAPI
loadOrdersBtn.addEventListener("click", async function () {

    const token = sessionStorage.getItem("access_token");

    ordersMessage.textContent = "Loading orders...";
    ordersTableBody.innerHTML = "";

    try {
        const response = await fetch("/orders?limit=100", {
            headers: {
                "Authorization": "Bearer " + token
            }
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load orders");
        }

        // Display orders in the table
        data.orders.forEach(order => {

            const row = document.createElement("tr");

            
        row.innerHTML = `
            <td>${order.id}</td>
            <td>${order.customer_id}</td>
            <td>${order.parlour_id}</td>
            <td>₹${order.total_inr}</td>
            <td>${order.status}</td>
            <td>${order.pickup_slot}</td>
            <td>
                <select class="status-select" data-order-id="${order.id}">
                    <option value="">Select Status</option>
                    <option value="accepted">Accepted</option>
                    <option value="preparing">Preparing</option>
                    <option value="ready">Ready</option>
                    <option value="collected">Collected</option>
                    <option value="cancelled">Cancelled</option>
                </select>
                <button type="button" class="update-status-btn"
                    data-order-id="${order.id}">
                    Update
                </button>
            </td>
        `;


            ordersTableBody.appendChild(row);
        });

        ordersMessage.textContent =
            `Showing ${data.orders.length} of ${data.total_orders} orders.`;

    } catch (error) {

        ordersMessage.textContent = error.message;
        console.error("Orders error:", error);

    }

});

// Update order status using FastAPI
ordersTableBody.addEventListener("click", async function (event) {

    // Check whether Update button was clicked
    const button = event.target.closest(".update-status-btn");

    if (!button) {
        return;
    }

    // Get order ID and selected status
    const orderId = button.dataset.orderId;
    const row = button.closest("tr");
    const statusSelect = row.querySelector(".status-select");
    const newStatus = statusSelect.value;

    // Check status selection
    if (!newStatus) {
        alert("Please select a status first.");
        return;
    }

    const token = sessionStorage.getItem("access_token");

    try {
        button.disabled = true;
        button.textContent = "Updating...";

        // Send PATCH request to FastAPI
        const response = await fetch(`/orders/${orderId}/status`, {
            method: "PATCH",
            headers: {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + token
            },
            body: JSON.stringify({
                status: newStatus
            })
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Status update failed");
        }

        // Update status displayed in the table
        row.cells[4].textContent = newStatus;

        alert("Order status updated successfully!");

    } catch (error) {

        alert(error.message);
        console.error("Status update error:", error);

    } finally {
        button.disabled = false;
        button.textContent = "Update";
    }

});

// Load complaints from FastAPI
async function loadComplaints() {

    const token = sessionStorage.getItem("access_token");
    const priority = priorityFilter.value;

    complaintsMessage.textContent = "Loading complaints...";
    complaintsTableBody.innerHTML = "";

    try {
        // Prepare API URL
        let url = "/complaints";

        if (priority) {
            url += "?priority=" + encodeURIComponent(priority);
        }

        // Send request to FastAPI
        const response = await fetch(url, {
            headers: {
                "Authorization": "Bearer " + token
            }
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load complaints");
        }

        if (data.length === 0) {
            complaintsTableBody.innerHTML =
                '<tr><td colspan="7">No complaints found.</td></tr>';

            complaintsMessage.textContent = "No complaints available.";
            return;
        }

        // Display complaints in table
        data.forEach(complaint => {

            const row = document.createElement("tr");

            row.innerHTML = `
                <td>${complaint.id}</td>
                <td>${complaint.parlour_id}</td>
                <td>${complaint.category}</td>
                <td>${complaint.priority}</td>
                <td>${complaint.sentiment}</td>
                <td>${complaint.summary}</td>
                <td>${complaint.needs_review ? "Yes" : "No"}</td>
            `;

            complaintsTableBody.appendChild(row);
        });

        complaintsMessage.textContent =
            `Showing ${data.length} complaints.`;

    } catch (error) {

        complaintsMessage.textContent = error.message;
        console.error("Complaint loading error:", error);

    }
}

// Load complaints button
loadComplaintsBtn.addEventListener("click", loadComplaints);

// Reload complaints when priority changes
priorityFilter.addEventListener("change", loadComplaints);
// Search for similar complaints
searchSimilarBtn.addEventListener("click", async function () {
    const query = similarQuery.value.trim();

    // Check minimum query length
    if (query.length < 3) {
        similarMessage.textContent =
            "Please enter at least 3 characters.";
        similarResults.innerHTML = "";
        return;
    }

    const token = sessionStorage.getItem("access_token");

    similarMessage.textContent = "Searching...";
    similarResults.innerHTML = "";

    try {
        const url =
            "/complaints/similar?q=" +
            encodeURIComponent(query) +
            "&k=3";

        const response = await fetch(url, {
            headers: {
                "Authorization": "Bearer " + token
            }
        });

        const data = await response.json();

        if (!response.ok) {
            throw new Error(
                data.detail || "Unable to search complaints."
            );
        }

        if (data.length === 0) {
            similarMessage.textContent =
                "No similar complaints found.";
            return;
        }

        data.forEach(function (complaint) {
            const card = document.createElement("div");
            card.className = "similar-result-card";

            const heading = document.createElement("h4");
            heading.textContent = "Complaint #" + complaint.id;

            const score = document.createElement("p");
            score.textContent =
                "Similarity Score: " + complaint.score;

            const description = document.createElement("p");
            description.textContent = complaint.text;

            card.appendChild(heading);
            card.appendChild(score);
            card.appendChild(description);

            similarResults.appendChild(card);
        });

        similarMessage.textContent =
            "Found " + data.length + " similar complaints.";

    } catch (error) {
        similarMessage.textContent = error.message;
        console.error("Similar complaint search error:", error);
    }
});

