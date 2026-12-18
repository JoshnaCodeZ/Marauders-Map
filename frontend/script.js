const API_URL = window.MARAUDERS_API_URL || "http://127.0.0.1:8000";

let allStaffMembers = [];
let authToken = localStorage.getItem("marauders_token");
let loggedInStaff = localStorage.getItem("marauders_staff_id");

async function readResponse(response) {
    const text = await response.text();
    if (!text) return {};
    try {
        return JSON.parse(text);
    } catch {
        throw new Error("The server returned an invalid response.");
    }
}

function getErrorMessage(result, fallback) {
    if (typeof result.detail === "string") return result.detail;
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

function showMessage(element, message, type = "success") {
    element.textContent = message;
    element.style.display = "block";
    element.style.visibility = "visible";
    element.style.opacity = "1";
    element.style.whiteSpace = "pre-line";
    const colors = {
        success: ["#176b3a", "#e9f7ed", "#269653"],
        error: ["#a12626", "#fff0f0", "#d9534f"],
        info: ["#76551c", "#fff8e8", "#c99a45"]
    };
    const [color, background, border] = colors[type];
    Object.assign(element.style, {
        color,
        backgroundColor: background,
        borderLeft: `4px solid ${border}`,
        padding: "12px",
        marginTop: "15px",
        borderRadius: "6px"
    });
}

function formatUpdatedAt(value) {
    if (!value) return "Last updated: Not yet recorded";
    const parsed = new Date(value);
    return Number.isNaN(parsed.getTime())
        ? "Last updated: Not yet recorded"
        : `Last updated: ${parsed.toLocaleString()}`;
}

function updateDepartmentOptions() {
    const dropdown = document.getElementById("departmentFilter");
    const selected = dropdown.value;
    const departments = [...new Set(
        allStaffMembers.map(staff => staff.department).filter(Boolean)
    )].sort((a, b) => a.localeCompare(b));
    dropdown.replaceChildren(new Option("All departments", ""));
    departments.forEach(department => dropdown.add(new Option(department, department)));
    if (departments.includes(selected)) dropdown.value = selected;
}

async function loadStaff() {
    const container = document.getElementById("staffContainer");
    try {
        const response = await fetch(`${API_URL}/staff`);
        const result = await readResponse(response);
        if (!response.ok) {
            throw new Error(getErrorMessage(result, "Unable to fetch staff records."));
        }
        allStaffMembers = result;
        updateDepartmentOptions();
        filterStaff();
        populateAppointmentStaff();
    } catch (error) {
        console.error("Staff loading error:", error);
        container.textContent = "Could not connect to the server. Check whether the backend is running.";
    }
}

function populateAppointmentStaff() {
    const dropdown = document.getElementById("appointmentStaff");
    const selected = dropdown.value;
    dropdown.replaceChildren(new Option("Select Faculty", ""));
    allStaffMembers.forEach(staff => {
        dropdown.add(new Option(
            `${staff.name} - ${staff.department}`,
            staff.staff_id
        ));
    });
    if (allStaffMembers.some(staff => staff.staff_id === selected)) {
        dropdown.value = selected;
    }
}

function displayStaff(staffList) {
    const container = document.getElementById("staffContainer");
    container.replaceChildren();
    if (!staffList.length) {
        container.textContent = "No staff members match your search.";
        return;
    }

    staffList.forEach(staff => {
        const status = staff.status || "Unknown";
        const card = document.createElement("article");
        card.className = "staff-card";
        const name = document.createElement("h3");
        name.textContent = staff.name;
        const designation = document.createElement("p");
        designation.textContent = staff.designation || "";
        const department = document.createElement("p");
        department.textContent = staff.department || "";
        const office = document.createElement("p");
        office.textContent = `Office: ${staff.office_location || "Not specified"}`;
        const availability = document.createElement("p");
        availability.className = "availability";
        availability.append("Availability: ");
        const statusText = document.createElement("strong");
        statusText.className = `status-${status.toLowerCase()}`;
        statusText.textContent = status;
        availability.append(statusText);
        const updated = document.createElement("p");
        updated.className = "last-updated";
        updated.textContent = formatUpdatedAt(staff.updated_at);
        card.append(name, designation, department, office, availability, updated);
        container.append(card);
    });
}

function filterStaff() {
    const query = document.getElementById("staffSearch").value.trim().toLowerCase();
    const department = document.getElementById("departmentFilter").value;
    displayStaff(allStaffMembers.filter(staff => {
        const matchesQuery = !query ||
            [staff.name, staff.department, staff.staff_id]
                .some(value => (value || "").toLowerCase().includes(query));
        return matchesQuery && (!department || staff.department === department);
    }));
}

function searchStaff() {
    filterStaff();
    document.getElementById("directory").scrollIntoView({ behavior: "smooth" });
}

function showLogin() {
    if (authToken && loggedInStaff) {
        logoutStaff();
        return;
    }
    document.getElementById("loginModal").style.display = "flex";
    document.getElementById("loginMessage").textContent = "";
}

function closeLogin() {
    document.getElementById("loginModal").style.display = "none";
}

function setStaffSession(token, staffId) {
    authToken = token;
    loggedInStaff = staffId;
    localStorage.setItem("marauders_token", token);
    localStorage.setItem("marauders_staff_id", staffId);
    document.getElementById("loginButton").textContent = "Logout";
    document.getElementById("staffDashboard").hidden = false;
    document.getElementById("availabilityButton").disabled = false;
}

function clearStaffSession() {
    localStorage.removeItem("marauders_token");
    localStorage.removeItem("marauders_staff_id");
    authToken = null;
    loggedInStaff = null;
    document.getElementById("loginButton").textContent = "Staff Login";
    document.getElementById("staffDashboard").hidden = true;
    document.getElementById("availabilityButton").disabled = true;
}

async function restoreStaffSession() {
    if (!authToken || !loggedInStaff) {
        clearStaffSession();
        return;
    }
    try {
        const response = await fetch(`${API_URL}/staff/me`, {
            headers: { Authorization: `Bearer ${authToken}` }
        });
        const result = await readResponse(response);
        if (!response.ok) throw new Error(getErrorMessage(result, "Login session expired."));
        setStaffSession(authToken, result.staff_id);
        renderStaffProfile(result);
        await loadStaffAppointments();
    } catch (error) {
        console.warn("Restoring staff session failed:", error);
        clearStaffSession();
    }
}

function renderStaffProfile(staff) {
    document.getElementById("staffProfile").textContent =
        `${staff.name} · ${staff.designation} · ${staff.department} · Office: ${staff.office_location || "Not specified"}`;
}

async function loginStaff() {
    const staffId = document.getElementById("loginStaffId").value.trim().toUpperCase();
    const password = document.getElementById("loginPassword").value;
    const message = document.getElementById("loginMessage");
    if (!staffId || !password) {
        showMessage(message, "Enter your Staff ID and password.", "error");
        return;
    }
    showMessage(message, "Logging in...", "info");
    try {
        const response = await fetch(`${API_URL}/login`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ staff_id: staffId, password })
        });
        const result = await readResponse(response);
        if (!response.ok) throw new Error(getErrorMessage(result, "Login failed."));
        setStaffSession(result.access_token, result.staff_id);
        renderStaffProfile(result);
        document.getElementById("loginPassword").value = "";
        showMessage(message, `Welcome, ${result.name}!`, "success");
        await loadStaffAppointments();
        setTimeout(closeLogin, 900);
    } catch (error) {
        console.error("Login error:", error);
        showMessage(message, error.message, "error");
    }
}

async function logoutStaff() {
    const token = authToken;
    clearStaffSession();
    if (!token) return;
    try {
        const response = await fetch(`${API_URL}/logout`, {
            method: "POST",
            headers: { Authorization: `Bearer ${token}` }
        });
        const result = await readResponse(response);
        if (!response.ok) throw new Error(getErrorMessage(result, "Server logout failed."));
        showMessage(document.getElementById("updateMessage"), "You have logged out securely.");
    } catch (error) {
        console.error("Logout error:", error);
        showMessage(
            document.getElementById("loginMessage"),
            `Local session cleared, but server logout could not be confirmed: ${error.message}`,
            "error"
        );
        document.getElementById("loginModal").style.display = "flex";
    }
}

async function updateAvailability() {
    const message = document.getElementById("updateMessage");
    if (!authToken || !loggedInStaff) {
        showMessage(message, "Please log in before updating availability.", "error");
        showLogin();
        return;
    }
    const button = document.getElementById("availabilityButton");
    button.disabled = true;
    showMessage(message, "Updating availability...", "info");
    try {
        const response = await fetch(
            `${API_URL}/staff/${encodeURIComponent(loggedInStaff)}/availability`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${authToken}`
                },
                body: JSON.stringify({
                    status: document.getElementById("staffStatus").value,
                    expires_in_minutes: Number(document.getElementById("expiryTime").value)
                })
            }
        );
        const result = await readResponse(response);
        if (response.status === 401) {
            clearStaffSession();
            throw new Error("Your session expired. Please log in again.");
        }
        if (!response.ok) throw new Error(getErrorMessage(result, "Availability update failed."));
        showMessage(
            message,
            `Your status is ${result.status}. ${formatUpdatedAt(result.updated_at)}`,
            "success"
        );
        await loadStaff();
    } catch (error) {
        console.error("Availability error:", error);
        showMessage(message, error.message, "error");
    } finally {
        button.disabled = false;
    }
}

async function loadStaffAppointments() {
    if (!authToken) return;
    const container = document.getElementById("staffAppointments");
    container.replaceChildren();
    const heading = document.createElement("h3");
    heading.textContent = "Appointment Requests";
    container.append(heading);
    try {
        const response = await fetch(`${API_URL}/staff/appointments`, {
            headers: { Authorization: `Bearer ${authToken}` }
        });
        const result = await readResponse(response);
        if (!response.ok) throw new Error(getErrorMessage(result, "Unable to load appointment requests."));
        if (!result.length) {
            const empty = document.createElement("p");
            empty.textContent = "No appointment requests yet.";
            container.append(empty);
            return;
        }
        result.forEach(appointment => {
            const card = document.createElement("article");
            card.className = "appointment-request";
            const title = document.createElement("h4");
            title.textContent = `#${appointment.appointment_id} · ${appointment.student_name}`;
            const details = document.createElement("p");
            details.textContent =
                `${appointment.student_email} · ${appointment.appointment_date} at ${appointment.appointment_time}`;
            const purpose = document.createElement("p");
            purpose.textContent = appointment.purpose;
            const status = document.createElement("p");
            status.textContent = `Status: ${appointment.status}`;
            card.append(title, details, purpose, status);
            if (appointment.status === "Pending") {
                const accept = document.createElement("button");
                accept.textContent = "Accept";
                accept.onclick = () => decideAppointment(appointment.appointment_id, "Accepted");
                const reject = document.createElement("button");
                reject.textContent = "Reject";
                reject.className = "secondary-action";
                reject.onclick = () => decideAppointment(appointment.appointment_id, "Rejected");
                card.append(accept, reject);
            }
            container.append(card);
        });
    } catch (error) {
        console.error("Appointment request loading error:", error);
        const errorMessage = document.createElement("p");
        errorMessage.textContent = error.message;
        container.append(errorMessage);
    }
}

async function decideAppointment(appointmentId, status) {
    try {
        const response = await fetch(
            `${API_URL}/staff/appointments/${appointmentId}/decision`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    Authorization: `Bearer ${authToken}`
                },
                body: JSON.stringify({ status })
            }
        );
        const result = await readResponse(response);
        if (!response.ok) throw new Error(getErrorMessage(result, "Unable to update appointment."));
        await loadStaffAppointments();
    } catch (error) {
        console.error("Appointment decision error:", error);
        showMessage(document.getElementById("loginMessage"), error.message, "error");
    }
}

function showBlockStaff(blockName) {
    const results = document.getElementById("mapResults");
    results.replaceChildren();
    const heading = document.createElement("h3");
    heading.textContent = `${blockName} – Staff Directory`;
    results.append(heading);
    const staffInBlock = allStaffMembers.filter(staff => staff.office_location === blockName);
    if (!staffInBlock.length) {
        results.append(document.createTextNode("No staff found in this block."));
        return;
    }
    staffInBlock.forEach(staff => {
        const row = document.createElement("p");
        row.textContent = `${staff.name} | ${staff.department} | ${staff.status || "Unknown"}`;
        results.append(row);
    });
}

async function bookAppointment() {
    const message = document.getElementById("appointmentMessage");
    const submitButton = document.querySelector(
        '#appointments button[onclick="bookAppointment()"]'
    );
    const appointment = {
        student_name: document.getElementById("studentName").value.trim(),
        student_email: document.getElementById("studentEmail").value.trim(),
        staff_id: document.getElementById("appointmentStaff").value,
        purpose: document.getElementById("appointmentPurpose").value.trim(),
        appointment_date: document.getElementById("appointmentDate").value,
        appointment_time: document.getElementById("appointmentTime").value
    };
    if (Object.values(appointment).some(value => !value)) {
        showMessage(message, "Please fill in all fields.", "error");
        return;
    }
    if (appointment.student_name.length < 2) {
        showMessage(message, "Name must contain at least 2 characters.", "error");
        return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(appointment.student_email)) {
        showMessage(message, "Please enter a valid email address.", "error");
        return;
    }
    if (appointment.purpose.length < 3) {
        showMessage(message, "Please provide a meaningful appointment purpose.", "error");
        return;
    }
    const today = new Date();
    const localToday = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
    if (appointment.appointment_date < localToday) {
        showMessage(message, "Appointment date cannot be in the past.", "error");
        return;
    }

    submitButton.disabled = true;
    submitButton.textContent = "Submitting...";
    showMessage(message, "Submitting your appointment request...", "info");
    try {
        const response = await fetch(`${API_URL}/appointments`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(appointment)
        });
        const result = await readResponse(response);
        if (!response.ok) throw new Error(getErrorMessage(result, "Appointment booking failed."));
        showMessage(
            message,
            `${result.message}\nAppointment ID: #${result.appointment_id}\nFaculty ID: ${result.staff_id}\nStatus: ${result.status}`,
            "success"
        );
        document.getElementById("lookupAppointmentId").value = result.appointment_id;
        document.getElementById("lookupStudentEmail").value = appointment.student_email;
    } catch (error) {
        console.error("Appointment booking error:", error);
        showMessage(message, error.message, "error");
    } finally {
        submitButton.disabled = false;
        submitButton.textContent = "Request Appointment";
    }
}

async function checkAppointmentStatus() {
    const resultElement = document.getElementById("studentAppointmentResult");
    const appointmentId = document.getElementById("lookupAppointmentId").value.trim();
    const email = document.getElementById("lookupStudentEmail").value.trim();
    if (!appointmentId || !email) {
        showMessage(resultElement, "Enter the appointment ID and booking email.", "error");
        return;
    }
    try {
        const query = new URLSearchParams({ student_email: email });
        const response = await fetch(
            `${API_URL}/appointments/${encodeURIComponent(appointmentId)}?${query}`
        );
        const result = await readResponse(response);
        if (!response.ok) throw new Error(getErrorMessage(result, "Unable to find that booking."));
        showMessage(
            resultElement,
            `Appointment #${result.appointment_id} · ${result.status}\n${result.appointment_date} at ${result.appointment_time}`,
            "success"
        );
    } catch (error) {
        showMessage(resultElement, error.message, "error");
    }
}

document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("availabilityButton").disabled = true;
    loadStaff();
    restoreStaffSession();

    document.getElementById("staffSearch").addEventListener("input", filterStaff);
    document.getElementById("staffSearch").addEventListener("keydown", event => {
        if (event.key === "Enter") searchStaff();
    });
    document.getElementById("loginPassword").addEventListener("keydown", event => {
        if (event.key === "Enter") loginStaff();
    });

    const dateInput = document.getElementById("appointmentDate");
    const today = new Date();
    dateInput.min = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
    window.setInterval(loadStaff, 30000);
});
