
const API_URL = "http://127.0.0.1:8000";

let allStaffMembers = [];

// Load staff from backend
async function loadStaff() {
    const container = document.getElementById("staffContainer");

    container.innerHTML = "<p>Loading staff members...</p>";

    try {
        const response = await fetch(`${API_URL}/staff`);

        if (!response.ok) {
            throw new Error("Unable to fetch staff records");
        }

        allStaffMembers = await response.json();

        displayStaff(allStaffMembers);

    } catch (error) {
        console.error("Error:", error);

        container.innerHTML =
            "<p>Could not connect to the server. Please check the backend.</p>";
    }
}

// Display staff cards
function displayStaff(staffList) {
    const container = document.getElementById("staffContainer");

    container.innerHTML = "";

    if (staffList.length === 0) {
        container.innerHTML = "<p>No staff members found.</p>";
        return;
    }

    staffList.forEach(staff => {
        const status = staff.status || "Unknown";

        const card = document.createElement("div");
        card.className = "staff-card";

        card.innerHTML = `
            <h3>${staff.name}</h3>
            <p>${staff.designation}</p>
            <p>${staff.department}</p>
            <p>Office: ${staff.office_location || "Not specified"}</p>
            <p>Staff ID: ${staff.staff_id}</p>
            <p class="availability">
                Availability:
                <strong class="status-${status.toLowerCase()}">
                    ${status}
                </strong>
            </p>
        `;

        container.appendChild(card);
    });
}

// Search staff
function searchStaff() {
    const searchValue = document
        .getElementById("staffSearch")
        .value.toLowerCase()
        .trim();

    const filteredStaff = allStaffMembers.filter(staff =>
        staff.name.toLowerCase().includes(searchValue) ||
        staff.department.toLowerCase().includes(searchValue) ||
        staff.staff_id.toLowerCase().includes(searchValue)
    );

    displayStaff(filteredStaff);
}

// Update staff availability
async function updateAvailability() {
    const staffId = document
        .getElementById("staffId")
        .value.trim()
        .toUpperCase();

    const status = document.getElementById("staffStatus").value;

    const duration = Number(
        document.getElementById("expiryTime").value
    );

    const message = document.getElementById("updateMessage");

    if (!staffId) {
        message.textContent = "Please enter your Staff ID.";
        return;
    }

    message.textContent = "Updating availability...";

    try {
        const response = await fetch(
            `${API_URL}/staff/${encodeURIComponent(staffId)}/availability`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    status: status,
                    expires_in_minutes: duration
                })
            }
        );

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Update failed");
        }

        message.textContent =
            `Success! Your status is now ${status}.`;

        await loadStaff();

    } catch (error) {
        console.error("Error:", error);

        message.textContent = error.message;
    }
}

// Load staff when website opens
document.addEventListener("DOMContentLoaded", loadStaff);
    