
// API base URL
const API_BASE = "http://127.0.0.1:8000";

// Login elements
const loginForm = document.getElementById("login-form");
const loginMessage = document.getElementById("message");
const loginBtn = document.getElementById("loginBtn");

// Dashboard elements
const loginCard = document.getElementById("login-card");
const dashboard = document.getElementById("app");
const adminName = document.getElementById("who");
const logoutBtn = document.getElementById("logout");

// Dashboard statistics
const totalOrdersElement = document.getElementById("totalOrders");
const pendingOrdersElement = document.getElementById("pendingOrders");
const totalComplaintsElement = document.getElementById("totalComplaints");

// Order management elements
const loadOrdersBtn = document.getElementById("loadOrdersBtn");
const ordersTableBody = document.getElementById("orders-body");
const ordersMessage = document.getElementById("orders-status");

// Complaint management elements
const loadComplaintsBtn = document.getElementById("loadComplaintsBtn");
const complaintsTableBody = document.getElementById("complaintsTableBody");
const complaintsMessage = document.getElementById("complaintsMessage");
const priorityFilter = document.getElementById("priorityFilter");
// Manager and admin tools
const managerTools = document.getElementById("manager-tools");

// Customer complaint form elements
const complaintCard = document.getElementById("complaint-card");
const complaintForm = document.getElementById("complaint-form");
const complaintParlour = document.getElementById("complaint-parlour");
const complaintText = document.getElementById("complaint-text");
const complaintResult = document.getElementById("complaint-result");

// Similar complaint search elements
const similarQuery = document.getElementById("similarQuery");
const searchSimilarBtn = document.getElementById("searchSimilarBtn");
const similarMessage = document.getElementById("similarMessage");
const similarResults = document.getElementById("similarResults");

// Logged-in user information
let currentUser = null;

// Helper function to read API responses
async function readJsonResponse(response, fallbackMessage) {
    const data = await response.json();

    if (!response.ok) {
        const detail = data.detail;
        const message = typeof detail === "string"
            ? detail
            : fallbackMessage;

        throw new Error(message || fallbackMessage);
    }

    return data;
}

// LOGIN
loginForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    const email = document.getElementById("email").value.trim();
    const password = document.getElementById("password").value;

    if (!email || !password) {
        loginMessage.textContent = "Please enter email and password.";
        loginMessage.style.color = "red";
        return;
    }

    const formData = new URLSearchParams();
    formData.append("username", email);
    formData.append("password", password);

    loginBtn.disabled = true;
    loginBtn.textContent = "Logging in...";
    loginMessage.textContent = "";

    try {
        // Authenticate user
        const response = await fetch(`${API_BASE}/auth/login`, {
            method: "POST",
            headers: {
                "Content-Type": "application/x-www-form-urlencoded"
            },
            body: formData
        });

        const data = await readJsonResponse(
            response,
            "Invalid email or password"
        );

        // Save access token
        localStorage.setItem("access_token", data.access_token);

        // Get user profile
        const profileResponse = await fetch(`${API_BASE}/users/me`, {
            headers: {
                "Authorization": "Bearer " + data.access_token
            }
        });

        const profileData = await readJsonResponse(
            profileResponse,
            "Unable to load user profile"
        );

        currentUser = profileData.user;

        // Save user information
        localStorage.setItem("role", currentUser.role);
        localStorage.setItem("user", JSON.stringify(currentUser));

        // Show dashboard
        loginCard.style.display = "none";
        dashboard.style.display = "block";

        adminName.textContent =
            `${currentUser.email} (${currentUser.role})`;

        // Show complaint form only to customers
        complaintCard.style.display =
            currentUser.role === "customer" ? "block" : "none";

        // Show complaint management and similar search only to managers/admins
        managerTools.style.display =
            currentUser.role === "parlour_manager" ||
            currentUser.role === "admin"
                ? "block"
                : "none";

        loginMessage.textContent = "";
        loginMessage.style.color = "green";

        // Load orders and dashboard statistics
        await loadOrders();
        loadDashboardData();

    } catch (error) {
        localStorage.removeItem("access_token");
        localStorage.removeItem("role");
        localStorage.removeItem("user");

        currentUser = null;

        loginMessage.textContent = error.message;
        loginMessage.style.color = "red";

    } finally {
        loginBtn.disabled = false;
        loginBtn.textContent = "Login";
    }
});


// LOAD DASHBOARD STATISTICS
async function loadDashboardData() {
    const token = localStorage.getItem("access_token");

    try {
        // Get orders visible to the logged-in user
        const response = await fetch(
            `${API_BASE}/orders?limit=100`,
            {
                headers: {
                    "Authorization": "Bearer " + token
                }
            }
        );

        const ordersData = await readJsonResponse(
            response,
            "Unable to load dashboard statistics"
        );

        const orders = Array.isArray(ordersData.orders)
            ? ordersData.orders
            : [];

        if (totalOrdersElement) {
            totalOrdersElement.textContent =
                ordersData.total_orders ?? orders.length;
        }

        const activeCount = orders.filter(
            order =>
                order.status === "placed" ||
                order.status === "accepted" ||
                order.status === "preparing" ||
                order.status === "ready"
        ).length;

        if (pendingOrdersElement) {
            pendingOrdersElement.textContent = activeCount;
        }

        // Only managers and admins can view complaints
        if (
            currentUser &&
            (
                currentUser.role === "parlour_manager" ||
                currentUser.role === "admin"
            )
        ) {
            const complaintsResponse = await fetch(
                `${API_BASE}/complaints`,
                {
                    headers: {
                        "Authorization": "Bearer " + token
                    }
                }
            );

            const complaintsData = await readJsonResponse(
                complaintsResponse,
                "Unable to load complaints"
            );

            if (totalComplaintsElement) {
                totalComplaintsElement.textContent =
                    Array.isArray(complaintsData)
                        ? complaintsData.length
                        : 0;
            }
        } else {
            if (totalComplaintsElement) {
                totalComplaintsElement.textContent = "0";
            }
        }

    } catch (error) {
        console.error("Dashboard error:", error);
    }
}


// LOGOUT
logoutBtn.addEventListener("click", function () {
    localStorage.removeItem("access_token");
    localStorage.removeItem("role");
    localStorage.removeItem("user");

    currentUser = null;

    dashboard.style.display = "none";
    loginCard.style.display = "flex";

    ordersTableBody.replaceChildren();
    complaintsTableBody.replaceChildren();

    complaintForm.reset();
    complaintResult.textContent = "";
    complaintResult.style.color = "";

    loginMessage.textContent = "";
    ordersMessage.textContent = "";
    complaintsMessage.textContent = "";
    similarMessage.textContent = "";

    similarResults.replaceChildren();

    loginForm.reset();
});

// ALLOWED ORDER STATUS PROGRESSION
const nextOrderStatus = {
    placed: "accepted",
    accepted: "preparing",
    preparing: "ready",
    ready: "collected"
};

// LOAD ORDERS
async function loadOrders() {
    const token = localStorage.getItem("access_token");

    ordersMessage.textContent = "Loading orders...";
    ordersMessage.style.color = "";
    ordersTableBody.replaceChildren();

    try {
        const response = await fetch(
            `${API_BASE}/orders?limit=20`,
            {
                headers: {
                    "Authorization": "Bearer " + token
                }
            }
        );

        const data = await readJsonResponse(
            response,
            "Unable to load orders"
        );

        const orders = Array.isArray(data.orders)
            ? data.orders
            : [];

        if (orders.length === 0) {
            ordersMessage.textContent = "No orders yet.";
            return;
        }

        orders.forEach(order => {
            const row = document.createElement("tr");

            const values = [
                order.id,
                order.customer_id,
                order.parlour_id,
                `INR ${order.total_inr}`,
                order.status,
                order.pickup_slot
            ];

            values.forEach(value => {
                const cell = document.createElement("td");

                cell.textContent =
                    value === null || value === undefined
                        ? ""
                        : String(value);

                row.appendChild(cell);
            });

            const actionCell = document.createElement("td");

            // Only managers and admins can update orders
                if (
                currentUser &&
                (
                    currentUser.role === "parlour_manager" ||
                    currentUser.role === "admin"
                )
            ) {
                const nextStatus = nextOrderStatus[order.status];

                if (nextStatus) {
                    const button = document.createElement("button");

                    button.type = "button";
                    button.textContent = `Mark ${nextStatus}`;
                    button.dataset.id = String(order.id);
                    button.dataset.next = nextStatus;

                    actionCell.appendChild(button);
                }
            }

            row.appendChild(actionCell);
            ordersTableBody.appendChild(row);
        });

        ordersMessage.textContent =
            `Showing ${orders.length} of ${data.total_orders ?? orders.length} orders.`;

    } catch (error) {
        ordersMessage.textContent = error.message;
        ordersMessage.style.color = "red";

        console.error("Orders error:", error);
    }
}

// MANUAL RELOAD ORDERS BUTTON
loadOrdersBtn.addEventListener("click", loadOrders);

// UPDATE ORDER STATUS
// One delegated listener handles all Mark buttons.
ordersTableBody.addEventListener("click", async function (event) {
    const target = event.target;

    if (
        !target ||
        target.tagName !== "BUTTON" ||
        !target.dataset.id ||
        !target.dataset.next
    ) {
        return;
    }

    const button = target;
    const orderId = button.dataset.id;
    const newStatus = button.dataset.next;

    const token = localStorage.getItem("access_token");

    button.disabled = true;
    button.textContent = "Updating...";

    try {
        const response = await fetch(
            `${API_BASE}/orders/${encodeURIComponent(orderId)}/status`,
            {
                method: "PATCH",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + token
                },
                body: JSON.stringify({
                    status: newStatus
                })
            }
        );

        await readJsonResponse(response, "Status update failed");

        // Reload orders after successful update
        await loadOrders();

    } catch (error) {
        ordersMessage.textContent = error.message;
        ordersMessage.style.color = "red";

        console.error("Status update error:", error);

        button.disabled = false;
        button.textContent = `Mark ${newStatus}`;
    }
});

// LOAD COMPLAINTS
async function loadComplaints() {
    const token = localStorage.getItem("access_token");

    const priority = priorityFilter
        ? priorityFilter.value
        : "";

    complaintsMessage.textContent = "Loading complaints...";
    complaintsMessage.style.color = "";

    complaintsTableBody.replaceChildren();

    try {
        let url = `${API_BASE}/complaints`;

        if (priority) {
            url += "?priority=" + encodeURIComponent(priority);
        }

        const response = await fetch(url, {
            headers: {
                "Authorization": "Bearer " + token
            }
        });

        const data = await readJsonResponse(
            response,
            "Unable to load complaints"
        );

        if (!Array.isArray(data) || data.length === 0) {
            const row = document.createElement("tr");
            const cell = document.createElement("td");

            cell.colSpan = 7;
            cell.textContent = "No complaints found.";

            row.appendChild(cell);
            complaintsTableBody.appendChild(row);

            complaintsMessage.textContent =
                "No complaints available.";

            return;
        }

        data.forEach(complaint => {
            const row = document.createElement("tr");

            const values = [
                complaint.id,
                complaint.parlour_id,
                complaint.category,
                complaint.priority,
                complaint.sentiment,
                complaint.summary,
                complaint.needs_review ? "Yes" : "No"
            ];

            values.forEach(value => {
                const cell = document.createElement("td");

                cell.textContent =
                    value === null || value === undefined
                        ? ""
                        : String(value);

                row.appendChild(cell);
            });

            complaintsTableBody.appendChild(row);
        });

        complaintsMessage.textContent =
            `Showing ${data.length} complaints.`;

    } catch (error) {
        complaintsMessage.textContent = error.message;
        complaintsMessage.style.color = "red";

        console.error("Complaint loading error:", error);
    }
}

// COMPLAINT MANAGEMENT BUTTON
loadComplaintsBtn.addEventListener("click", loadComplaints);

// FILTER COMPLAINTS BY PRIORITY
if (priorityFilter) {
    priorityFilter.addEventListener("change", loadComplaints);
}

// CUSTOMER SUBMITS A COMPLAINT
complaintForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    const token = localStorage.getItem("access_token");

    const parlourId = Number(complaintParlour.value);
    const text = complaintText.value.trim();

    complaintResult.textContent = "";
    complaintResult.style.color = "";

    if (
        !Number.isInteger(parlourId) ||
        parlourId <= 0 ||
        !text
    ) {
        complaintResult.textContent =
            "Please enter a valid parlour ID and complaint.";

        complaintResult.style.color = "red";
        return;
    }

    const submitButton = complaintForm.querySelector(
        'button[type="submit"]'
    );

    if (submitButton) {
        submitButton.disabled = true;
    }

    try {
        const response = await fetch(`${API_BASE}/complaints`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + token
            },
            body: JSON.stringify({
                parlour_id: parlourId,
                text: text
            })
        });

        const data = await readJsonResponse(
            response,
            "Unable to submit complaint"
        );

        complaintResult.textContent =
            `Filed as ${data.category} / ${data.priority} - ${data.summary}`;

        complaintResult.style.color = "green";

        // Clear complaint text after success
        complaintText.value = "";

    } catch (error) {
        complaintResult.textContent = error.message;
        complaintResult.style.color = "red";

        console.error("Complaint submission error:", error);

    } finally {
        if (submitButton) {
            submitButton.disabled = false;
        }
    }
});

// SEARCH FOR SIMILAR COMPLAINTS
searchSimilarBtn.addEventListener("click", async function () {
    const query = similarQuery.value.trim();

    if (query.length < 3) {
        similarMessage.textContent =
            "Please enter at least 3 characters.";

        similarResults.replaceChildren();
        return;
    }

    const token = localStorage.getItem("access_token");

    similarMessage.textContent = "Searching...";
    similarResults.replaceChildren();

    try {
        const url =
            `${API_BASE}/complaints/similar?q=` +
            encodeURIComponent(query) +
            "&k=3";

        const response = await fetch(url, {
            headers: {
                "Authorization": "Bearer " + token
            }
        });

        const data = await readJsonResponse(
            response,
            "Unable to search complaints."
        );

        if (!Array.isArray(data) || data.length === 0) {
            similarMessage.textContent =
                "No similar complaints found.";

            return;
        }

        data.forEach(complaint => {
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

        console.error(
            "Similar complaint search error:",
            error
        );
    }
});
