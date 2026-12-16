
const API_URL = "http://127.0.0.1:8000";

let allStaffMembers = [];
let authToken = localStorage.getItem("marauders_token");
let loggedInStaff = localStorage.getItem("marauders_staff_id");


// ========================================
// COMMON HELPER FUNCTIONS
// ========================================

// Read backend response safely
async function readResponse(response) {
    const text = await response.text();

    try {
        return text ? JSON.parse(text) : {};
    } catch {
        return {};
    }
}


// Convert backend errors into readable messages
function getErrorMessage(result, fallback) {

    if (typeof result.detail === "string") {
        return result.detail;
    }

    if (Array.isArray(result.detail)) {

        return result.detail.map(error => {

            const field = error.loc?.slice(-1)[0] || "Input";

            const fieldName = String(field)
                .replaceAll("_", " ")
                .replace(/\b\w/g, letter => letter.toUpperCase());

            return `${fieldName}: ${error.msg}`;

        }).join("\n");
    }

    return result.message || fallback;
}


// Display messages without disappearing
function showMessage(element, message, type = "success") {

    element.textContent = message;

    element.style.display = "block";
    element.style.visibility = "visible";
    element.style.opacity = "1";
    element.style.animation = "none";
    element.style.transition = "none";
    element.style.whiteSpace = "pre-line";

    if (type === "success") {
        element.style.color = "#176b3a";
        element.style.backgroundColor = "#e9f7ed";
        element.style.borderLeft = "4px solid #269653";
    }
    else if (type === "error") {
        element.style.color = "#a12626";
        element.style.backgroundColor = "#fff0f0";
        element.style.borderLeft = "4px solid #d9534f";
    }
    else {
        element.style.color = "#76551c";
        element.style.backgroundColor = "#fff8e8";
        element.style.borderLeft = "4px solid #c99a45";
    }

    element.style.padding = "12px";
    element.style.marginTop = "15px";
    element.style.borderRadius = "6px";
}


// ========================================
// LOAD STAFF
// ========================================

async function loadStaff() {

    const container = document.getElementById("staffContainer");

    container.textContent = "Loading staff members...";

    try {

        const response = await fetch(`${API_URL}/staff`);

        const result = await readResponse(response);

        if (!response.ok) {
            throw new Error(
                getErrorMessage(result, "Unable to fetch staff records.")
            );
        }

        allStaffMembers = result;

        displayStaff(allStaffMembers);

    }
    catch (error) {

        console.error("Staff loading error:", error);

        container.textContent =
            "Could not connect to the server. Check whether the backend is running.";

    }
}


// ========================================
// DISPLAY STAFF
// ========================================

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

        statusText.className =
            `status-${status.toLowerCase()}`;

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


// ========================================
// SEARCH STAFF
// ========================================

function searchStaff() {

    const searchValue = document
        .getElementById("staffSearch")
        .value
        .toLowerCase()
        .trim();

    const filteredStaff = allStaffMembers.filter(staff =>

        (staff.name || "").toLowerCase().includes(searchValue) ||

        (staff.department || "").toLowerCase().includes(searchValue) ||

        (staff.staff_id || "").toLowerCase().includes(searchValue)

    );

    displayStaff(filteredStaff);
}


// ========================================
// LOGIN MODAL
// ========================================

function showLogin() {

    document.getElementById("loginModal").style.display = "flex";

    document.getElementById("loginMessage").textContent = "";

}


function closeLogin() {

    document.getElementById("loginModal").style.display = "none";

}


// ========================================
// STAFF LOGIN
// ========================================

async function loginStaff() {

    const staffId = document
        .getElementById("loginStaffId")
        .value
        .trim()
        .toUpperCase();

    const password = document
        .getElementById("loginPassword")
        .value;

    const message = document.getElementById("loginMessage");

    if (!staffId || !password) {

        showMessage(
            message,
            "Enter your Staff ID and password.",
            "error"
        );

        return;
    }

    showMessage(message, "Logging in...", "info");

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

        const result = await readResponse(response);

        if (!response.ok) {

            throw new Error(
                getErrorMessage(result, "Login failed.")
            );

        }

        authToken = result.access_token;

        loggedInStaff = result.staff_id;

        localStorage.setItem("marauders_token", authToken);

        localStorage.setItem("marauders_staff_id", loggedInStaff);

        showMessage(
            message,
            `Welcome, ${result.name}!`,
            "success"
        );

        document.getElementById("staffId").value = loggedInStaff;

        document.getElementById("loginPassword").value = "";

        setTimeout(() => {
            closeLogin();
        }, 1200);

    }
    catch (error) {

        console.error("Login error:", error);

        showMessage(message, error.message, "error");

    }
}


// ========================================
// LOGOUT
// ========================================

function logoutStaff() {

    localStorage.removeItem("marauders_token");

    localStorage.removeItem("marauders_staff_id");

    authToken = null;

    loggedInStaff = null;

    document.getElementById("staffId").value = "";

    alert("You have logged out successfully.");

}


// ========================================
// UPDATE AVAILABILITY
// ========================================

async function updateAvailability() {

    const staffId = document
        .getElementById("staffId")
        .value
        .trim()
        .toUpperCase();

    const status = document.getElementById("staffStatus").value;

    const duration = Number(
        document.getElementById("expiryTime").value
    );

    const message = document.getElementById("updateMessage");

    if (!authToken || !loggedInStaff) {

        showMessage(
            message,
            "Please log in before updating availability.",
            "error"
        );

        showLogin();

        return;
    }

    if (staffId !== loggedInStaff) {

        showMessage(
            message,
            "You can only update your own availability.",
            "error"
        );

        return;
    }

    showMessage(message, "Updating availability...", "info");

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

        const result = await readResponse(response);

        if (response.status === 401) {

            logoutStaff();

            throw new Error(
                "Your session expired. Please log in again."
            );

        }

        if (!response.ok) {

            throw new Error(
                getErrorMessage(result, "Availability update failed.")
            );

        }

        showMessage(
            message,
            `Success! Your status is now ${result.status}.`,
            "success"
        );

        await loadStaff();

    }
    catch (error) {

        console.error("Availability error:", error);

        showMessage(message, error.message, "error");

    }
}


// ========================================
// CAMPUS MAP
// ========================================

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


// ========================================
// LOAD FACULTY FOR APPOINTMENTS
// ========================================

async function loadAppointmentStaff() {

    const dropdown = document.getElementById("appointmentStaff");

    try {

        const response = await fetch(`${API_URL}/staff`);

        const result = await readResponse(response);

        if (!response.ok) {

            throw new Error("Unable to load faculty members.");

        }

        const staffMembers = result;

        dropdown.innerHTML =
            '<option value="">Select Faculty</option>';

        staffMembers.forEach(staff => {

            const option = document.createElement("option");

            option.value = staff.staff_id;

            option.textContent =
                `${staff.name} - ${staff.department}`;

            dropdown.appendChild(option);

        });

    }
    catch (error) {

        console.error("Appointment faculty loading error:", error);

        dropdown.innerHTML =
            '<option value="">Could not load faculty</option>';

    }

}


// ========================================
// BOOK APPOINTMENT
// ========================================

async function bookAppointment() {

    const message = document.getElementById("appointmentMessage");

    const submitButton = document.querySelector(
        '#appointments button[onclick="bookAppointment()"]'
    );

    const appointment = {

        student_name: document
            .getElementById("studentName")
            .value
            .trim(),

        student_email: document
            .getElementById("studentEmail")
            .value
            .trim(),

        staff_id: document
            .getElementById("appointmentStaff")
            .value,

        purpose: document
            .getElementById("appointmentPurpose")
            .value
            .trim(),

        appointment_date: document
            .getElementById("appointmentDate")
            .value,

        appointment_time: document
            .getElementById("appointmentTime")
            .value

    };


    // Validate empty fields

    if (Object.values(appointment).some(value => !value)) {

        showMessage(
            message,
            "Please fill in all fields.",
            "error"
        );

        return;
    }


    // Validate student name

    if (appointment.student_name.length < 2) {

        showMessage(
            message,
            "Name must contain at least 2 characters.",
            "error"
        );

        return;
    }


    // Validate email

    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(appointment.student_email)) {

        showMessage(
            message,
            "Please enter a valid email address.",
            "error"
        );

        return;
    }


    // Validate purpose

    if (appointment.purpose.length < 3) {

        showMessage(
            message,
            "Please provide a meaningful appointment purpose.",
            "error"
        );

        return;
    }


    // Prevent past appointment dates

    const today = new Date();

    const localToday =
        `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;

    if (appointment.appointment_date < localToday) {

        showMessage(
            message,
            "Appointment date cannot be in the past.",
            "error"
        );

        return;
    }


    // Prevent duplicate submissions

    if (submitButton) {
        submitButton.disabled = true;
        submitButton.textContent = "Submitting...";
    }

    showMessage(
        message,
        "Submitting your appointment request...",
        "info"
    );


    try {

        const response = await fetch(`${API_URL}/appointments`, {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(appointment)

        });


        const result = await readResponse(response);


        if (!response.ok) {

            throw new Error(
                getErrorMessage(result, "Appointment booking failed.")
            );

        }


        // SUCCESS CONFIRMATION

        const confirmation =

            `${result.message || "Appointment booked successfully!"}\n\n` +

            `Appointment ID: #${result.appointment_id}\n` +

            `Faculty ID: ${result.staff_id}\n` +

            `Status: ${result.status}`;


        showMessage(
            message,
            confirmation,
            "success"
        );


        // Keep confirmation visible.
        // Do not clear the form automatically.

        console.log("Appointment confirmation:", result);

    }
    catch (error) {

        console.error("Appointment booking error:", error);

        showMessage(
            message,
            error.message,
            "error"
        );

    }
    finally {

        if (submitButton) {

            submitButton.disabled = false;

            submitButton.textContent = "Request Appointment";

        }

    }

}


// ========================================
// KEYBOARD SUPPORT & INITIALIZATION
// ========================================

document.addEventListener("DOMContentLoaded", () => {

    // Load staff directory

    loadStaff();

    // Load faculty dropdown

    loadAppointmentStaff();


    // Staff search using Enter key

    document.getElementById("staffSearch")
        .addEventListener("keydown", event => {

            if (event.key === "Enter") {

                searchStaff();

            }

        });


    // Staff login using Enter key

    document.getElementById("loginPassword")
        .addEventListener("keydown", event => {

            if (event.key === "Enter") {

                loginStaff();

            }

        });


    // Set minimum appointment date to today

    const dateInput = document.getElementById("appointmentDate");

    const today = new Date();

    const localToday =
        `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;

    dateInput.min = localToday;


    // Restore logged-in staff ID

    if (loggedInStaff) {

        document.getElementById("staffId").value = loggedInStaff;

    }

});
