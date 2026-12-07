
const API_URL = "http://127.0.0.1:8000";

let allStaffMembers = [];
let authToken = localStorage.getItem("marauders_token");
let loggedInStaff = localStorage.getItem("marauders_staff_id");

// -----------------------------
// LOAD STAFF
// -----------------------------

async function loadStaff() {
    const container = document.getElementById("staffContainer");
    container.textContent = "Loading staff members...";

    try {
        const response = await fetch(`${API_URL}/staff`);

        if (!response.ok) {
            throw new Error("Unable to fetch staff records");
        }

        allStaffMembers = await response.json();
        displayStaff(allStaffMembers);

    } catch (error) {
        console.error("Staff loading error:", error);
        container.textContent =
            "Could not connect to the server. Check whether the backend is running.";
    }
}

// -----------------------------
// DISPLAY STAFF
// -----------------------------

function displayStaff(staffList) {
    const container = document.getElementById("staffContainer");
    container.innerHTML = "";

    if (!staffList.length) {
        container.textContent = "No staff members found.";
        return;
    }

    staffList.forEach(staff => {
        const status = staff.status || "Unknown";

        const card = document.createElement("div");
        card.className = "staff-card";

        const name = document.createElement("h3");
        name.textContent = staff.name;

        const designation = document.createElement("p");
        designation.textContent = staff.designation || "";

        const department = document.createElement("p");
        department.textContent = staff.department || "";

        const office = document.createElement("p");
        office.textContent =
            `Office: ${staff.office_location || "Not specified"}`;

        const id = document.createElement("p");
        id.textContent = `Staff ID: ${staff.staff_id}`;

        const availability = document.createElement("p");
        availability.className = "availability";
        availability.append("Availability: ");

        const statusText = document.createElement("strong");
        statusText.className = `status-${status.toLowerCase()}`;
        statusText.textContent = status;

        availability.appendChild(statusText);

        card.append(
            name,
            designation,
            department,
            office,
            id,
            availability
        );

        container.appendChild(card);
    });
}

// -----------------------------
// SEARCH STAFF
// -----------------------------

function searchStaff() {
    const searchValue = document
        .getElementById("staffSearch")
        .value.toLowerCase()
        .trim();

    const filteredStaff = allStaffMembers.filter(staff =>
        (staff.name || "").toLowerCase().includes(searchValue) ||
        (staff.department || "").toLowerCase().includes(searchValue) ||
        (staff.staff_id || "").toLowerCase().includes(searchValue)
    );

    displayStaff(filteredStaff);
}

// -----------------------------
// LOGIN MODAL
// -----------------------------

function showLogin() {
    document.getElementById("loginModal").style.display = "flex";
    document.getElementById("loginMessage").textContent = "";
}

function closeLogin() {
    document.getElementById("loginModal").style.display = "none";
}

// -----------------------------
// STAFF LOGIN
// -----------------------------

async function loginStaff() {
    const staffId = document
        .getElementById("loginStaffId")
        .value.trim()
        .toUpperCase();

    const password = document
        .getElementById("loginPassword")
        .value;

    const message = document.getElementById("loginMessage");

    if (!staffId || !password) {
        message.textContent = "Enter your Staff ID and password.";
        return;
    }

    message.textContent = "Logging in...";

    try {
        const response = await fetch(`${API_URL}/login`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                staff_id: staffId,
                password: password
            })
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Login failed");
        }

        authToken = result.access_token;
        loggedInStaff = result.staff_id;

        localStorage.setItem("marauders_token", authToken);
        localStorage.setItem("marauders_staff_id", loggedInStaff);

        message.textContent = `Welcome, ${result.name}!`;

        document.getElementById("staffId").value = loggedInStaff;
        document.getElementById("loginPassword").value = "";

        setTimeout(() => {
            closeLogin();
        }, 1000);

    } catch (error) {
        console.error("Login error:", error);
        message.textContent = error.message;
    }
}

// -----------------------------
// LOGOUT
// -----------------------------

function logoutStaff() {
    localStorage.removeItem("marauders_token");
    localStorage.removeItem("marauders_staff_id");

    authToken = null;
    loggedInStaff = null;

    document.getElementById("staffId").value = "";
    alert("You have logged out successfully.");
}

// -----------------------------
// UPDATE AVAILABILITY
// -----------------------------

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

    if (!authToken || !loggedInStaff) {
        message.textContent = "Please log in before updating availability.";
        showLogin();
        return;
    }

    if (staffId !== loggedInStaff) {
        message.textContent =
            "You can only update your own availability.";
        return;
    }

    message.textContent = "Updating availability...";

    try {
        const response = await fetch(
            `${API_URL}/staff/${encodeURIComponent(staffId)}/availability`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Authorization": `Bearer ${authToken}`
                },
                body: JSON.stringify({
                    status: status,
                    expires_in_minutes: duration
                })
            }
        );

        const result = await response.json();

        if (response.status === 401) {
            logoutStaff();
            throw new Error("Your session expired. Please log in again.");
        }

        if (!response.ok) {
            throw new Error(result.detail || "Availability update failed.");
        }

        message.textContent =
            `Success! Your status is now ${result.status}.`;

        await loadStaff();

    } catch (error) {
        console.error("Availability error:", error);
        message.textContent = error.message;
    }
}

// -----------------------------
// CAMPUS MAP
// -----------------------------

function showBlockStaff(blockName) {
    const results = document.getElementById("mapResults");

    const staffInBlock = allStaffMembers.filter(
        staff => staff.office_location === blockName
    );

    results.innerHTML = "";

    const heading = document.createElement("h3");
    heading.textContent = `${blockName} – Staff Directory`;
    results.appendChild(heading);

    if (staffInBlock.length === 0) {
        results.appendChild(
            document.createTextNode("No staff found in this block.")
        );
        return;
    }

    staffInBlock.forEach(staff => {
        const card = document.createElement("p");

        card.textContent =
            `${staff.name} | ${staff.department} | ${staff.status || "Unknown"}`;

        results.appendChild(card);
    });
}

// -----------------------------
// LOAD FACULTY FOR APPOINTMENTS
// -----------------------------

async function loadAppointmentStaff() {
    const dropdown = document.getElementById("appointmentStaff");

    try {
        const response = await fetch(`${API_URL}/staff`);

        if (!response.ok) {
            throw new Error("Unable to load faculty members.");
        }

        const staffMembers = await response.json();

        dropdown.innerHTML =
            '<option value="">Select Faculty</option>';

        staffMembers.forEach(staff => {
            const option = document.createElement("option");

            option.value = staff.staff_id;
            option.textContent =
                `${staff.name} - ${staff.department}`;

            dropdown.appendChild(option);
        });

    } catch (error) {
        console.error("Appointment faculty loading error:", error);

        dropdown.innerHTML =
            '<option value="">Could not load faculty</option>';
    }
}

// -----------------------------
// BOOK APPOINTMENT
// -----------------------------

async function bookAppointment() {
    const message = document.getElementById("appointmentMessage");

    const appointment = {
        student_name: document.getElementById("studentName").value.trim(),
        student_email: document.getElementById("studentEmail").value.trim(),
        staff_id: document.getElementById("appointmentStaff").value,
        purpose: document.getElementById("appointmentPurpose").value.trim(),
        appointment_date: document.getElementById("appointmentDate").value,
        appointment_time: document.getElementById("appointmentTime").value
    };

    if (Object.values(appointment).some(value => !value)) {
        message.textContent = "Please fill in all fields.";
        return;
    }

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(appointment.student_email)) {
        message.textContent = "Please enter a valid email address.";
        return;
    }

    message.textContent = "Submitting appointment request...";

    try {
        const response = await fetch(`${API_URL}/appointments`, {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(appointment)
        });

        const result = await response.json();

        if (!response.ok) {
            throw new Error(result.detail || "Appointment booking failed.");
        }

        message.textContent =
            `Success! Appointment ID: ${result.appointment_id}. Your request is Pending.`;

    } catch (error) {
        console.error("Appointment booking error:", error);
        message.textContent = error.message;
    }
}

// -----------------------------
// KEYBOARD SUPPORT
// -----------------------------

document.addEventListener("DOMContentLoaded", () => {

    loadStaff();
    loadAppointmentStaff();

    document.getElementById("staffSearch")
        .addEventListener("keydown", event => {
            if (event.key === "Enter") {
                searchStaff();
            }
        });

    document.getElementById("loginPassword")
        .addEventListener("keydown", event => {
            if (event.key === "Enter") {
                loginStaff();
            }
        });

});
