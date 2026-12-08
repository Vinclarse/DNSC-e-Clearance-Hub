
// =================================
// DNSC E-CLEARANCE HUB
// FRONTEND APPLICATION
// =================================

// API configuration
const API_BASE_URL = "/api/v1";


function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, character => {
        const entities = {
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#39;"
        };

        return entities[character];
    });
}


// Session storage keys
const TOKEN_KEY = "hub_access_token";
const USER_KEY = "hub_user";

// HTML elements
const loginPage = document.getElementById("loginPage");
const appPage = document.getElementById("appPage");

const loginForm = document.getElementById("loginForm");
const usernameInput = document.getElementById("username");
const passwordInput = document.getElementById("password");

const togglePassword = document.getElementById("togglePassword");
const errorMessage = document.getElementById("errorMessage");

const logoutButton = document.getElementById("logoutButton");


// =================================
// 1. AUTHENTICATION HEADERS
// =================================

function authHeaders() {

    const token = sessionStorage.getItem(TOKEN_KEY);

    return {
        "Authorization": `Bearer ${token}`
    };
}


// =================================
// 2. SHARED API HELPER
// =================================

function userDisplayName(user) {
    if (!user) return "Hub User";
    const full = [user.firstname, user.lastname].filter(Boolean).join(" ").trim();
    return full || user.display_name || user.username || "Hub User";
}


async function api(path, options = {}) {

    const headers = {
        ...authHeaders(),
        ...options.headers
    };

    if (options.body && !headers["Content-Type"] && !(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
    }

    const response = await fetch(`${API_BASE_URL}${path}`, {
        ...options,
        headers: headers
    });

    if (response.status === 401 && path !== "/auth/login") {
        clearSession();
        showLoginScreen();
        throw new Error("Your session has expired. Please log in again.");
    }

    if (response.status === 204) {
        return null;
    }

    const contentType = response.headers.get("content-type") || "";
    let data = null;

    if (contentType.includes("application/json")) {
        data = await response.json().catch(() => ({}));
    } else {
        data = await response.text();
    }

    if (!response.ok) {
        let message = (data && data.detail) || "Something went wrong.";

        if (Array.isArray(message)) {
            message = message.map(item => {
                const location = item.loc ? item.loc.join(" → ") : "Validation error";
                return `${location}: ${item.msg || "Invalid value"}`;
            }).join("\n");
        } else if (typeof message === "object" && message !== null) {
            message = message.message || JSON.stringify(message);
        }

        if (response.status === 401) {
            message = "Invalid credentials.";
        }

        if (response.status === 403) {
            message = "You are not allowed to perform this action.";
        }

        throw new Error(message);
    }

    return data;
}

// =================================
// TOAST NOTIFICATIONS
// =================================

function showNotification(message, type = "success") {

    const notification = document.createElement("div");

    notification.className = `toast-notification ${type}`;
    notification.textContent = message;
    notification.setAttribute("role", type === "error" ? "alert" : "status");
    notification.setAttribute("aria-live", "polite");

    document.body.appendChild(notification);

    requestAnimationFrame(() => {
        notification.classList.add("show");
    });

    setTimeout(() => {
        notification.classList.remove("show");

        setTimeout(() => {
            notification.remove();
        }, 300);
    }, 3500);
}


// =================================
// 3. LOGIN FUNCTION
// =================================

async function login(username, password) {

    const data = await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({
            username: username,
            password: password
        })
    });

    sessionStorage.setItem(TOKEN_KEY, data.access_token);

    let user = data.user || {};
    try {
        const me = await api("/auth/me");
        user = { ...user, ...me };
    } catch (_error) {
        user = {
            ...user,
            username: user.username || username
        };
    }

    sessionStorage.setItem(USER_KEY, JSON.stringify(user));
    showDashboard(user);
}


// =================================
// 4. ROLE-BASED SIDEBAR NAVIGATION
// =================================

const roleTabs = {

    student: [

        { id: "dashboard", label: "Dashboard", icon: "/assets/feature-progress-tracking.svg" },
        { id: "clearance", label: "My Clearance", icon: "/assets/feature-office-approval.svg" },
        { id: "history", label: "Clearance History", icon: "/assets/status-completed.svg" },
        { id: "profile", label: "My Profile", icon: "/assets/role-student.svg" }

    ],

    staff: [

        { id: "clearance", label: "Clearance Look-up", icon: "/assets/feature-office-approval.svg" },
        { id: "staff", label: "Office Desk", icon: "/assets/role-clearance-officer.svg" },
        { id: "reports", label: "Reports", icon: "/assets/feature-secure-records.svg" },
        { id: "deadline", label: "Deadline", icon: "/assets/status-pending.svg" },
        { id: "verify", label: "Verify Slip", icon: "/assets/feature-qr-verification.svg" }

    ],

    admin: [

        { id: "dashboard", label: "Dashboard", icon: "/assets/feature-progress-tracking.svg" },
        { id: "students", label: "Student Records", icon: "/assets/role-student.svg" },
        { id: "officers", label: "Officer Management", icon: "/assets/role-clearance-officer.svg" },
        { id: "monitoring", label: "Clearance Monitoring", icon: "/assets/status-in-progress.svg" },
        { id: "reports", label: "Reports", icon: "/assets/feature-secure-records.svg" },
        { id: "settings", label: "Settings", icon: "/assets/role-administrator.svg" }

    ]

};

const OFFICE_ICONS = {
    library: "/assets/office-library.svg",
    accounting: "/assets/office-accounting.svg",
    student_affairs: "/assets/office-student-affairs.svg",
    registrar: "/assets/shield-check.svg"
};

const STATUS_ICONS = {
    cleared: "/assets/status-approved.svg",
    hold: "/assets/status-rejected.svg",
    pending: "/assets/status-pending.svg",
    unknown: "/assets/status-in-progress.svg"
};

function officeIconSrc(officeKey) {
    return OFFICE_ICONS[officeKey] || "/assets/feature-office-approval.svg";
}

function statusIconSrc(statusClass) {
    return STATUS_ICONS[statusClass] || STATUS_ICONS.unknown;
}


// =================================
// 5. SECTION DESCRIPTIONS
// =================================

const sectionDescriptions = {

    dashboard: {
        description: "",
        heading: "",
        message: "You are successfully logged in to DNSC e-Clearance Hub."
    },

    clearance: {
        description: "Look up and review a student's clearance status.",
        heading: "Clearance Look-up",
        message: "Enter a student ID to view their clearance status."
    },

    staff: {
        description: "Review and update student clearance for your assigned office.",
        heading: "Office Desk",
        message: "Manage office sign-offs and student clearance concerns."
    },

    history: {
        description: "Review your previous clearance records.",
        heading: "Clearance History",
        message: "Your completed clearance records will appear here."
    },

    profile: {
        description: "View your administrator account information and security details.",
        heading: "My Profile",
        message: "Manage and review your administrator account information."
    },

    deficiencies: {
        description: "Review flagged clearance items and submitted proofs.",
        heading: "Deficiencies & Proofs",
        message: "Department deficiencies and student submissions will appear here."
    },

    cohort: {
        description: "Monitor student clearance progress by department.",
        heading: "Cohort Overview",
        message: "Student clearance statistics will appear here."
    },

    verify: {
        description: "Verify the authenticity of completed clearance slips.",
        heading: "Verify Slip",
        message: "Clearance verification tools will appear here."
    },

    reports: {
        description: "View and monitor clearance reports.",
        heading: "Reports",
        message: "Your department or system reports will appear here."
    },

    students: {
        description: "Manage student enrollment and account records.",
        heading: "Student Records",
        message: "Student records will appear here."
    },

    officers: {
        description: "Manage clearing officer accounts and assignments.",
        heading: "Officer Management",
        message: "Officer management tools will appear here."
    },

    monitoring: {
        description: "Monitor clearance completion across departments.",
        heading: "Clearance Monitoring",
        message: "Overall clearance monitoring will appear here."
    },

    settings: {
        description: "Manage system settings and configurations.",
        heading: "Settings",
        message: "System settings will appear here."
    },

    deadline: {
        description: "View the current clearance schedule and deadline.",
        heading: "Clearance Deadline",
        message: "View the clearance deadline and scheduled working days."
    }

};


// =================================
// 6. DISPLAY DASHBOARD
// =================================

function showDashboard(user) {

    if (!user || !roleTabs[user.role]) {
        logout();
        return;
    }

    loginPage.hidden = true;
    appPage.hidden = false;

    const displayName = userDisplayName(user);

    document.getElementById("displayName").textContent = displayName;

    const profileName = document.getElementById("profileButtonName");
    const profileInitial = document.getElementById("profileInitial");

    if (profileName) {
        profileName.textContent = displayName;
    }

    if (profileInitial) {
        profileInitial.textContent = displayName.charAt(0).toUpperCase();
    }

    document.getElementById("userRole").textContent =
        user.role === "staff"
            ? "Clearing Officer"
            : user.role.toUpperCase();

    let details = "";

    if (user.role === "student") {
        details = user.student_id || "";
    } else if (user.role === "staff") {
        details = user.office || "";
    }

    document.getElementById("userDetails").textContent =
        details;

    // Set dashboard title
    document.querySelector(".topbar h2").textContent =
        user.role === "student"
            ? "Student Portal"
            : user.role === "staff"
                ? "Clearing Officer Portal"
                : "Administrator Portal";

    renderNavigation(user.role);

}


// =================================
// 7. RENDER SIDEBAR NAVIGATION
// =================================

function renderNavigation(role) {

    const navigation = document.getElementById("roleNavigation");

    navigation.innerHTML = "";

    const tabs = roleTabs[role];

    if (!tabs) {
        logout();
        return;
    }

    tabs.forEach(tab => {

        const button = document.createElement("button");

        button.type = "button";
        button.className = "nav-button";

        button.innerHTML = `
            <span class="nav-icon"><img class="nav-icon-img" src="${tab.icon}" alt=""></span>
            <span>${tab.label}</span>
        `;

        button.addEventListener("click", function () {

            // Remove active state from other buttons
            document.querySelectorAll(".nav-button").forEach(item => {
                item.classList.remove("active");
            });

            // Highlight selected navigation
            button.classList.add("active");

            // Display selected section
            showSection(tab.id);

        });

        navigation.appendChild(button);

    });

    // Open Dashboard by default
    const dashboardButton = navigation.querySelector(
        '[class="nav-button"]'
    );

    if (dashboardButton) {
        dashboardButton.classList.add("active");
    }

    showSection(tabs[0].id);

}


// =================================
// 8. SWITCH DASHBOARD SECTIONS
// =================================

async function loadAdminDashboard() {

    const dashboardContent =
        document.getElementById("dashboardContent");

    dashboardContent.innerHTML = `
        <div class="admin-dashboard">

            <div class="dashboard-welcome">
                <div>
                    <h2>Good day, Admin!</h2>
                    <p>
                        Here's an overview of your e-Clearance system.
                    </p>
                </div>
                <div class="dashboard-date" id="dashboardDate"></div>
            </div>

            <div class="dashboard-stat-grid">

                <div class="dashboard-stat-card">
                    <div class="dashboard-stat-label">
                        Total Students
                    </div>
                    <div class="dashboard-stat-value"
                        id="studentCount">Loading...</div>
                    <div class="dashboard-stat-note">
                        Student records
                    </div>
                </div>

                <div class="dashboard-stat-card">
                    <div class="dashboard-stat-label">
                        Clearing Officers
                    </div>
                    <div class="dashboard-stat-value"
                         id="officerCount">Loading...</div>
                    <div class="dashboard-stat-note">
                        Registered officer accounts
                    </div>
                </div>

                <div class="dashboard-stat-card">
                    <div class="dashboard-stat-label">
                        Completed Clearances
                    </div>
                    <div class="dashboard-stat-value" id="completedClearanceCount">
                        Loading...
                    </div>
                    <div class="dashboard-stat-note">
                        Completed student records
                    </div>
                </div>

                <div class="dashboard-stat-card">
                    <div class="dashboard-stat-label">
                        Pending Clearances
                    </div>
                    <div class="dashboard-stat-value" id="pendingClearanceCount">
                        Loading...
                    </div>
                    <div class="dashboard-stat-note">
                        Awaiting completion
                    </div>
                </div>

            </div>

            <div class="dashboard-main-grid">

                <div class="dashboard-panel">
                    <div class="dashboard-panel-heading">
                        <h3>Clearance Overview</h3>
                        <span>Overall Progress</span>
                    </div>

                    <div class="dashboard-clearance-overview" id="dashboardClearanceOverview">
                        <p>Loading clearance statistics...</p>
                    </div>
                </div>

                <div class="dashboard-panel">
                    <div class="dashboard-panel-heading">
                        <h3>Department Overview</h3>
                    </div>

                    <div class="dashboard-department-overview" id="dashboardDepartmentOverview">
                        <p>Loading department statistics...</p>
                    </div>
                </div>

            </div>

            <div class="dashboard-panel dashboard-activity-panel">
                <div class="dashboard-panel-heading">
                    <h3>Recent System Activities</h3>
                </div>

                <div id="dashboardRecentActivities"
                    class="dashboard-recent-activities">
                    <p>Loading recent activities...</p>
                </div>
            </div>

        </div>
    `;

    document.getElementById("dashboardDate").textContent =
        new Date().toLocaleDateString("en-PH", {
            weekday: "long",
            year: "numeric",
            month: "long",
            day: "numeric"
        });

    const officerCount =
        document.getElementById("officerCount");

    const studentCount =
        document.getElementById("studentCount");

    const completedClearanceCount =
        document.getElementById("completedClearanceCount");

    const pendingClearanceCount =
        document.getElementById("pendingClearanceCount");

    try {

        const studentResult = await api("/students?limit=1&offset=0");

        studentCount.textContent =
            studentResult.total ?? "—";

        const result = await api("/officers?limit=1&offset=0");

        officerCount.textContent =
            result.total ?? "—";

        const clearanceRecords = await api("/reports/clearance?format=json");

        const completed = clearanceRecords.filter(
            student => student.overall === "CLEARED"
        ).length;

        const pending = clearanceRecords.filter(
            student => student.overall === "HOLD"
        ).length;

        completedClearanceCount.textContent = completed;
        pendingClearanceCount.textContent = pending;

        const totalClearanceRecords = clearanceRecords.length;

        const completionRate = totalClearanceRecords > 0
            ? Math.round((completed / totalClearanceRecords) * 100)
            : 0;

        document.getElementById("dashboardClearanceOverview").innerHTML = `
            <div class="dashboard-overview-stats">
                <div>
                    <span>Total Records</span>
                    <strong>${totalClearanceRecords}</strong>
                </div>

                <div>
                    <span>Completed</span>
                    <strong>${completed}</strong>
                </div>

                <div>
                    <span>On Hold</span>
                    <strong>${pending}</strong>
                </div>
            </div>

            <div class="dashboard-progress-section">
                <div class="dashboard-progress-heading">
                    <span>Overall Completion</span>
                    <strong>${completionRate}%</strong>
                </div>

                <div class="dashboard-progress-track">
                    <div class="dashboard-progress-fill"
                        style="width: ${completionRate}%"></div>
                </div>
            </div>
        `;

        const departments = [
            { name: "Library", key: "library" },
            { name: "Accounting", key: "accounting" },
            { name: "Student Affairs", key: "student_affairs" },
            { name: "Registrar", key: "registrar" }
        ];

        document.getElementById("dashboardDepartmentOverview").innerHTML = `
            <div class="dashboard-department-list">
                ${departments.map(department => {
                    const cleared = clearanceRecords.filter(
                        student => student[department.key] === "CLEARED"
                    ).length;

                    const percentage = totalClearanceRecords > 0
                        ? Math.round((cleared / totalClearanceRecords) * 100)
                        : 0;

                    return `
                        <div class="dashboard-department-item">
                            <div class="dashboard-department-heading">
                                <span class="department-label">
                                    <img class="department-icon" src="${officeIconSrc(department.key)}" alt="">
                                    ${department.name}
                                </span>
                                <strong>${cleared} / ${totalClearanceRecords}</strong>
                            </div>

                            <div class="dashboard-progress-track">
                                <div class="dashboard-progress-fill"
                                    style="width: ${percentage}%"></div>
                            </div>

                            <small>${percentage}% cleared</small>
                        </div>
                    `;
                }).join("")}
            </div>
        `;
        const activityContainer =
            document.getElementById("dashboardRecentActivities");

        try {
            const activityResult = await api("/admin/audit?limit=5&offset=0");

            if (!activityResult.data || activityResult.data.length === 0) {
                activityContainer.innerHTML = `
                    <div class="dashboard-empty-state">
                        <div class="dashboard-empty-icon">◷</div>
                        <p>No system activities recorded yet.</p>
                    </div>
                `;
            } else {
                activityContainer.innerHTML = activityResult.data.map(activity => `
                    <div class="dashboard-activity-item">
                        <div class="dashboard-activity-icon">◷</div>
                        <div class="dashboard-activity-details">
                            <strong>${escapeHTML(activity.action)}</strong>
                            <p>${escapeHTML(activity.target_type || activity.entity_type || "system")}</p>
                            <small>
                                ${escapeHTML(activity.actor_username || activity.actor_user_id || "system")}
                                ·
                                ${escapeHTML(activity.created_at || "")}
                            </small>
                        </div>
                    </div>
                `).join("");
            }
        } catch (activityError) {
            activityContainer.innerHTML = `
                <div class="dashboard-empty-state">
                    <div class="dashboard-empty-icon">◷</div>
                    <p>Activity feed unavailable.</p>
                </div>
            `;
            console.error("Unable to load audit feed:", activityError);
        }

    } catch (error) {
        if (officerCount.textContent === "Loading...") {
            officerCount.textContent = "Unavailable";
        }
        console.error("Unable to load dashboard stats:", error);
    }

}

// =================================
// ADMIN CLEARANCE MONITORING
// =================================

async function loadAdminMonitoring() {

    const dashboardContent =
        document.getElementById("dashboardContent");

    dashboardContent.innerHTML = `
        <div class="admin-monitoring-page">

            <div class="monitoring-stat-grid">

                <div class="monitoring-stat-card">
                    <div class="monitoring-stat-label">
                        Total Students
                    </div>
                    <div class="monitoring-stat-value" id="monitoringTotal">
                        Loading...
                    </div>
                    <div class="monitoring-stat-note">
                        Student clearance records
                    </div>
                </div>

                <div class="monitoring-stat-card">
                    <div class="monitoring-stat-label">
                        Fully Cleared
                    </div>
                    <div class="monitoring-stat-value" id="monitoringCleared">
                        Loading...
                    </div>
                    <div class="monitoring-stat-note">
                        Completed all office sign-offs
                    </div>
                </div>

                <div class="monitoring-stat-card">
                    <div class="monitoring-stat-label">
                        On Hold
                    </div>
                    <div class="monitoring-stat-value" id="monitoringHold">
                        Loading...
                    </div>
                    <div class="monitoring-stat-note">
                        Clearance still has pending items
                    </div>
                </div>

                <div class="monitoring-stat-card">
                    <div class="monitoring-stat-label">
                        Completion Rate
                    </div>
                    <div class="monitoring-stat-value" id="monitoringRate">
                        Loading...
                    </div>
                    <div class="monitoring-stat-note">
                        Overall clearance completion
                    </div>
                </div>

            </div>
            <div class="monitoring-table-panel">

                <div class="monitoring-table-heading">
                    <div>
                        <h3>Student Clearance Records</h3>
                        <p>View clearance status across all offices.</p>
                    </div>
                </div>

                <div class="monitoring-table-toolbar">

                    <input
                        type="text"
                        id="monitoringSearch"
                        placeholder="Search student ID or name..."
                    >

                    <select id="monitoringProgramFilter">
                        <option value="">All Programs</option>
                    </select>

                    <select id="monitoringStatusFilter">
                        <option value="">All Statuses</option>
                        <option value="CLEARED">Cleared</option>
                        <option value="HOLD">On Hold</option>
                    </select>

                </div>

                <div class="monitoring-table-wrapper">

                    <table class="monitoring-table">

                        <thead>
                            <tr>
                                <th>Student ID</th>
                                <th>Student Name</th>
                                <th>Program</th>
                                <th>Year Level</th>
                                <th>Library</th>
                                <th>Accounting</th>
                                <th>Student Affairs</th>
                                <th>Registrar</th>
                                <th>Overall Status</th>
                            </tr>
                        </thead>

                        <tbody id="monitoringTableBody">
                            <tr>
                                <td colspan="9">Loading clearance records...</td>
                            </tr>
                        </tbody>

                    </table>

                </div>

                <div class="monitoring-pagination"
                    id="monitoringPagination"
                ></div>

            </div>

        </div>
    `;

        try {

            const clearanceRecords =
                await api("/reports/clearance?format=json");
            
            const tableBody =
                document.getElementById("monitoringTableBody");

            const programFilter =
                document.getElementById("monitoringProgramFilter");

            const programs = [
                ...new Set(clearanceRecords.map(student => student.program_code))
            ].sort();

            programFilter.innerHTML = `
                <option value="">All Programs</option>
                ${programs.map(program => `
                    <option value="${program}">${program}</option>
                `).join("")}
            `;

            const totalStudents = clearanceRecords.length;

            const searchInput =
                document.getElementById("monitoringSearch");

            const statusFilter =
                document.getElementById("monitoringStatusFilter");

            let monitoringCurrentPage = 1;
            const monitoringPageSize = 10;

            const paginationContainer =
                document.getElementById("monitoringPagination");

            paginationContainer.addEventListener("click", event => {

                const button = event.target.closest("button[data-page]");

                if (!button) return;

                monitoringCurrentPage = Number(button.dataset.page);

                filterMonitoringTable();

            });

            function filterMonitoringTable() {

                const searchTerm = searchInput.value.toLowerCase();
                const selectedProgram = programFilter.value;
                const selectedStatus = statusFilter.value;

                const filteredRecords = clearanceRecords.filter(student => {

                    const matchesSearch =
                        student.student_id.toLowerCase().includes(searchTerm) ||
                        student.name.toLowerCase().includes(searchTerm);

                    const matchesProgram =
                        !selectedProgram ||
                        student.program_code === selectedProgram;

                    const matchesStatus =
                        !selectedStatus ||
                        student.overall === selectedStatus;

                    return matchesSearch && matchesProgram && matchesStatus;
                });

                const totalPages = Math.ceil(
                    filteredRecords.length / monitoringPageSize
                );

                if (monitoringCurrentPage > totalPages) {
                    monitoringCurrentPage = Math.max(1, totalPages);
                }

                const startIndex =
                    (monitoringCurrentPage - 1) * monitoringPageSize;

                const paginatedRecords = filteredRecords.slice(
                    startIndex,
                    startIndex + monitoringPageSize
                );

                tableBody.innerHTML = paginatedRecords.length > 0
                    ? paginatedRecords.map(student => `
                        <tr>
                            <td>${student.student_id}</td>
                            <td>${student.name}</td>
                            <td>${student.program_code}</td>
                            <td>${student.year_level}</td>
                            <td><span class="status-badge ${student.library.toLowerCase()}">${student.library}</span></td>
                            <td><span class="status-badge ${student.accounting.toLowerCase()}">${student.accounting}</span></td>
                            <td><span class="status-badge ${student.student_affairs.toLowerCase()}">${student.student_affairs}</span></td>
                            <td><span class="status-badge ${student.registrar.toLowerCase()}">${student.registrar}</span></td>
                            <td><span class="status-badge ${student.overall.toLowerCase()}">${student.overall}</span></td>
                        </tr>
                    `).join("")
                    : `
                        <tr>
                            <td colspan="9" class="monitoring-empty-state">
                                No matching clearance records found.
                            </td>
                        </tr>
                    `;

                    const startRecord = filteredRecords.length === 0
                        ? 0
                        : startIndex + 1;

                    const endRecord = Math.min(
                        startIndex + monitoringPageSize,
                        filteredRecords.length
                    );

                    paginationContainer.innerHTML = `
                        <div class="pagination-info">
                            Showing ${startRecord}-${endRecord} of ${filteredRecords.length} records
                        </div>

                        <div class="pagination-controls">
                            <button
                                type="button"
                                data-page="${monitoringCurrentPage - 1}"
                                ${monitoringCurrentPage === 1 ? "disabled" : ""}
                            >
                                Previous
                            </button>

                            <span>
                                Page ${monitoringCurrentPage} of ${Math.max(1, totalPages)}
                            </span>

                            <button
                                type="button"
                                data-page="${monitoringCurrentPage + 1}"
                                ${monitoringCurrentPage >= totalPages ? "disabled" : ""}
                            >
                                Next
                            </button>
                        </div>
                    `;

            }

            searchInput.addEventListener("input", () => {
                monitoringCurrentPage = 1;
                filterMonitoringTable();
            });

            programFilter.addEventListener("change", () => {
                monitoringCurrentPage = 1;
                filterMonitoringTable();
            });

            statusFilter.addEventListener("change", () => {
                monitoringCurrentPage = 1;
                filterMonitoringTable();
            });

            filterMonitoringTable();

            const clearedStudents = clearanceRecords.filter(
                student => student.overall === "CLEARED"
            ).length;

            const holdStudents = clearanceRecords.filter(
                student => student.overall === "HOLD"
            ).length;

            const completionRate = totalStudents > 0
                ? ((clearedStudents / totalStudents) * 100).toFixed(1)
                : "0.0";

            document.getElementById("monitoringTotal").textContent =
                totalStudents;

            document.getElementById("monitoringCleared").textContent =
                clearedStudents;

            document.getElementById("monitoringHold").textContent =
                holdStudents;

            document.getElementById("monitoringRate").textContent =
                `${completionRate}%`;

        } catch (error) {

            console.error(
                "Unable to load clearance records:",
                error
            );

        }
}

// =================================
// ADMIN REPORTS
// =================================

async function loadAdminReports() {
    const dashboardContent =
        document.getElementById("dashboardContent");

    dashboardContent.innerHTML = `
        <div class="admin-reports-page">

            <div class="reports-section-heading">
                <div>
                    <h3>Export Reports</h3>
                    <p>Select a file format to download the clearance records.</p>
                </div>
                <span class="reports-format-count">3 FORMATS AVAILABLE</span>
            </div>

            <div class="report-download-section">

                <div class="report-format-card">
                    <div class="report-card-top">
                        <div class="report-format-icon csv-icon">
                            CSV
                        </div>
                        <span class="report-file-label">.CSV FILE</span>
                    </div>

                    <div class="report-card-info">
                        <h4>CSV Report</h4>
                        <p>
                            Export records in spreadsheet format.
                            Ideal for Excel and data analysis.
                        </p>
                    </div>

                    <button
                        class="btn-primary"
                        onclick="downloadClearanceReport('csv', this)">
                        Download CSV
                    </button>
                </div>

                <div class="report-format-card">
                    <div class="report-card-top">
                        <div class="report-format-icon json-icon">
                            { }
                        </div>
                        <span class="report-file-label">.JSON FILE</span>
                    </div>

                    <div class="report-card-info">
                        <h4>JSON Report</h4>
                        <p>
                            Export structured data for system
                            integration and data processing.
                        </p>
                    </div>

                    <button
                        class="btn-primary"
                        onclick="downloadClearanceReport('json', this)">
                        Download JSON
                    </button>
                </div>

                <div class="report-format-card">
                    <div class="report-card-top">
                        <div class="report-format-icon xml-icon">
                            &lt; &gt;
                        </div>
                        <span class="report-file-label">.XML FILE</span>
                    </div>

                    <div class="report-card-info">
                        <h4>XML Report</h4>
                        <p>
                            Export structured records for
                            document exchange and compatibility.
                        </p>
                    </div>

                    <button
                        class="btn-primary"
                        onclick="downloadClearanceReport('xml', this)">
                        Download XML
                    </button>
                </div>

            </div>

            <div class="reports-privacy">
                <span class="reports-privacy-icon">✓</span>
                <div>
                    <strong>Data Privacy Protection</strong>
                    <p>
                        Student identification numbers are masked
                        in exported reports to protect student privacy.
                    </p>
                </div>
            </div>

        </div>
    `;
}

// =================================
// STAFF CLEARANCE LOOK-UP
// =================================

function loadStaffClearance() {

    const dashboardContent =
        document.getElementById("dashboardContent");

    dashboardContent.innerHTML = `
        <div class="staff-clearance-page">

            <div class="monitoring-table-panel staff-search-panel">

                <div class="staff-search-heading">
                    <div class="staff-search-icon">
                        <span>⌕</span>
                    </div>

                    <div>
                        <h3>Find a Student</h3>
                        <p>Search using the student's registered ID number.</p>
                    </div>
                </div>

                <form id="staffClearanceForm">

                    <div class="staff-search-form">

                        <div class="form-group">
                            <label for="staffStudentId">Student ID</label>

                            <input
                                type="text"
                                id="staffStudentId"
                                placeholder="Enter Student ID (e.g. 2026-45942)"
                                pattern="[0-9]{4}-[0-9]{5}"
                                required
                            >
                        </div>

                        <button type="submit" class="btn-primary staff-search-button">
                            <span>Search Clearance</span>
                        </button>

                    </div>

                    <p class="staff-search-hint">
                        Enter the student's ID to retrieve their clearance record.
                    </p>

                </form>

                <div id="staffClearanceResult"></div>

            </div>

        </div>
    `;

        const form = document.getElementById("staffClearanceForm");

    form.addEventListener("submit", async function (event) {

        event.preventDefault();

        const studentId =
            document.getElementById("staffStudentId").value.trim();

        const result =
            document.getElementById("staffClearanceResult");

        result.innerHTML = "<p>Searching clearance...</p>";

        try {

            const data = await api(
                `/students/${encodeURIComponent(studentId)}/clearance`
            );

            const officesHTML = Object.entries(data.offices || {})
                .map(([office, details]) => {

                    const status = details.status || "UNKNOWN";
                    const statusClass = status.toLowerCase()
                        .replace(/[^a-z0-9-]/g, "");

                    return `
                        <div class="clearance-office-item">

                            <div class="office-icon-badge">
                                <img src="${officeIconSrc(office)}" alt="" width="18" height="18">
                            </div>

                            <div class="office-clearance-details">
                                <h4>${escapeHTML(
                                    office.replace(/_/g, " ")
                                )}</h4>

                                <p>${escapeHTML(
                                    details.reason || "No remarks provided."
                                )}</p>
                            </div>

                            <span class="status-badge status-${statusClass}">
                                <img class="status-badge-icon" src="${statusIconSrc(statusClass)}" alt="">
                                ${escapeHTML(status)}
                            </span>

                        </div>
                    `;
                })
                .join("");

            result.innerHTML = `
                <div class="staff-clearance-result">

                    <div class="student-clearance-info">

                        <div class="student-info-main">
                            <div class="student-info-avatar">
                                ${escapeHTML((data.name || "S").charAt(0).toUpperCase())}
                            </div>

                            <div>
                                <h3>${escapeHTML(data.name || "Student")}</h3>
                                <span class="student-id-label">
                                    ${escapeHTML(data.student_id || "")}
                                </span>
                            </div>
                        </div>

                        <div class="student-info-details">
                            <div>
                                <span>Program</span>
                                <strong>${escapeHTML(data.program_name || "N/A")}</strong>
                            </div>

                            <div>
                                <span>Year Level</span>
                                <strong>${escapeHTML(data.year_level ?? "N/A")}</strong>
                            </div>
                        </div>

                    </div>

                    <div class="overall-clearance-status">

                        <div class="overall-status-info">
                            <div class="overall-status-icon">
                                <span>✓</span>
                            </div>

                            <div>
                                <h3>Overall Clearance</h3>
                                <p>Current student clearance standing</p>
                            </div>
                        </div>

                        <span class="overall-status-badge status-${escapeHTML(
                            (data.overall || "unknown").toLowerCase()
                        )}">
                            ${escapeHTML(data.overall || "UNKNOWN")}
                        </span>

                    </div>

                    <div class="clearance-office-list">
                        <h3>Office Clearance Status</h3>
                        ${officesHTML}
                    </div>

                </div>
            `;

        } catch (error) {

            result.innerHTML = `
                <p class="error-message">
                    ${escapeHTML(error.message || "Unable to retrieve clearance.")}
                </p>
            `;

        }

    });

}

async function loadStaffOfficeDesk() {

    const dashboardContent =
        document.getElementById("dashboardContent");

    const user = JSON.parse(
        sessionStorage.getItem(USER_KEY) || "{}"
    );

    const office = user.office;

    const allowedOffices = [
        "library",
        "accounting",
        "student_affairs"
    ];

    if (!allowedOffices.includes(office)) {
        dashboardContent.innerHTML = `
            <p class="error-message">
                Your account does not have a valid office assignment.
                Please contact the administrator.
            </p>
        `;
        return;
    }

    dashboardContent.innerHTML = `
        <div class="staff-clearance-container">

            <div class="staff-search-card">
                <h3>Find a Student</h3>

                <form id="officeDeskSearchForm" class="staff-search-form">
                    <input
                        type="text"
                        id="officeDeskStudentId"
                        placeholder="Enter Student ID"
                        required
                    >

                    <button type="submit" class="btn-primary">
                        Search Student
                    </button>
                </form>
            </div>

            <div id="officeDeskModal" class="office-modal" hidden>
                <div class="office-modal-backdrop"></div>

                <div class="office-modal-content">

                    <div class="office-modal-header">
                        <div>
                            <h3>Student Clearance Details</h3>
                            <p>Review student information and update clearance.</p>
                        </div>

                        <button
                            type="button"
                            id="closeOfficeModal"
                            class="office-modal-close"
                        >
                            &times;
                        </button>
                    </div>

                    <div id="officeDeskResult"></div>

                </div>
            </div>

            <div class="staff-search-card office-student-records">

                <div class="staff-section-header">
                    <h3>Student Clearance Records</h3>
                    <p>View student records and their current clearance status.</p>
                </div>

                <div id="officeStudentTable">
                    <p>Loading student records...</p>
                </div>

            </div>

        </div>
    `;

    loadOfficeStudentRecords();

    const officeModal =
        document.getElementById("officeDeskModal");

    document.getElementById("closeOfficeModal")
        .addEventListener("click", function () {
            officeModal.hidden = true;
        });

    document.querySelector(".office-modal-backdrop")
        .addEventListener("click", function () {
            officeModal.hidden = true;
        });

    const searchForm =
    document.getElementById("officeDeskSearchForm");

searchForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const studentId =
        document.getElementById("officeDeskStudentId").value.trim();

    const resultContainer =
        document.getElementById("officeDeskResult");

    if (!studentId) return;

    resultContainer.innerHTML = `
        <p>Searching for student...</p>
    `;

    try {

        const data = await api(
            `/students/${encodeURIComponent(studentId)}/clearance`
        );

        resultContainer.innerHTML = `
            <div class="office-modal-body">
                <div class="office-modal-student">

                <div class="office-modal-student-heading">
                    <div class="office-modal-avatar">
                        ${escapeHTML((data.name || "S").charAt(0).toUpperCase())}
                    </div>

                    <div class="office-modal-student-name">
                        <h3>${escapeHTML(data.name || "Student")}</h3>
                        <span>${escapeHTML(data.student_id || studentId)}</span>
                    </div>

                    <span class="office-modal-overall-status">
                        ${escapeHTML(data.overall || "UNKNOWN")}
                    </span>
                </div>

                <div class="office-modal-student-details">

                    <div class="office-modal-detail">
                        <span>Program</span>
                        <strong>${escapeHTML(data.program_name || "—")}</strong>
                    </div>

                    <div class="office-modal-detail">
                        <span>Year Level</span>
                        <strong>${escapeHTML(data.year_level ?? "—")}</strong>
                    </div>

                </div>

            </div>

                <div class="office-action-section">
                    <h4>Update ${escapeHTML(office.replaceAll("_", " "))} Clearance</h4>

                    <label for="officeActionReason">Reason / Remarks</label>

                    <textarea
                        id="officeActionReason"
                        placeholder="Enter reason or remarks..."
                        required
                    ></textarea>

                    <div class="office-action-buttons">
                        <button
                            type="button"
                            class="btn-primary"
                            id="officeSignoffBtn"
                        >
                            Sign Off
                        </button>

                        <button
                            type="button"
                            class="btn-secondary"
                            id="officeHoldBtn"
                        >
                            Place on Hold
                        </button>
                    </div>
                </div>
            </div>
        `;

        officeModal.hidden = false;

    } catch (error) {

        resultContainer.innerHTML = `
            <p class="error-message">
                ${escapeHTML(error.message || "Unable to find student.")}
            </p>
        `;
        return;
    }

    const signoffButton =
        document.getElementById("officeSignoffBtn");

    signoffButton.addEventListener("click", async function () {

        const reason =
            document.getElementById("officeActionReason").value.trim();

        if (!reason) {
            alert("Please enter a reason or remarks.");
            return;
        }

        try {

            await api(`/offices/${encodeURIComponent(office)}/signoff`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    student_id: studentId,
                    reason: reason
                })
            });

            alert("Student clearance signed off successfully.");

            searchForm.requestSubmit();

        } catch (error) {

            alert(error.message || "Unable to sign off student.");

        }

    });

    const holdButton =
        document.getElementById("officeHoldBtn");

    holdButton.addEventListener("click", async function () {

        const reason =
            document.getElementById("officeActionReason").value.trim();

        if (!reason) {
            alert("Please enter a reason for placing this student on hold.");
            return;
        }

        try {

            await api(`/offices/${encodeURIComponent(office)}/hold`, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    student_id: studentId,
                    reason: reason
                })
            });

            alert("Student clearance placed on hold successfully.");

            searchForm.requestSubmit();

        } catch (error) {

            alert(error.message || "Unable to place student on hold.");

        }

    });

});
}


async function downloadClearanceReport(format, button) {
    const originalText = button.textContent;

    try {
        button.disabled = true;
        button.textContent = "Downloading...";

        const response = await fetch(
            `${API_BASE_URL}/reports/clearance?format=${format}`,
            {
                headers: authHeaders()
            }
        );

        if (response.status === 401) {
            logout();
            throw new Error("Your session has expired. Please log in again.");
        }

        if (!response.ok) {
            throw new Error("Unable to download the clearance report.");
        }

        const blob = await response.blob();
        const url = URL.createObjectURL(blob);

        const link = document.createElement("a");
        link.href = url;
        link.download = `dnsc-clearance-report.${format}`;

        document.body.appendChild(link);
        link.click();
        link.remove();

        URL.revokeObjectURL(url);

        showNotification(
            `${format.toUpperCase()} report downloaded successfully.`,
            "success"
        );

    } catch (error) {
        showNotification(error.message, "error");

    } finally {
        button.disabled = false;
        button.textContent = originalText;
    }
}



// =================================
// ADMIN STUDENT RECORDS
// =================================

async function loadAdminStudents() {

    const dashboardContent =
        document.getElementById("dashboardContent");

    dashboardContent.innerHTML = `
        <div class="student-records-page">

            <div class="student-records-summary">
                <div class="student-summary-card">
                    <span>Total Students</span>
                    <strong id="totalStudents">—</strong>
                </div>

                <div class="student-summary-card">
                    <span>Enrolled</span>
                    <strong id="enrolledStudents">—</strong>
                </div>

                <div class="student-summary-card">
                    <span>On Leave</span>
                    <strong id="leaveStudents">—</strong>
                </div>
            </div>

            <div class="student-records-panel">

                <div class="student-records-toolbar">
                    <div>
                        <h3>Student Directory</h3>
                        <p>View synced student records from the Registrar.</p>
                    </div>

                    <div class="student-records-filters">

                        <input
                            type="search"
                            id="studentSearch"
                            placeholder="Search student ID or name..."
                        >

                        <select id="programFilter">
                            <option value="">All Programs</option>
                        </select>

                        <select id="yearFilter">
                            <option value="">All Year Levels</option>
                            <option value="1">1st Year</option>
                            <option value="2">2nd Year</option>
                            <option value="3">3rd Year</option>
                            <option value="4">4th Year</option>
                        </select>

                        <select id="statusFilter">
                            <option value="">All Statuses</option>
                        </select>

                    </div>
                </div>

                <div class="student-table-wrapper">
                    <table class="student-records-table">
                        <thead>
                            <tr>
                                <th>Student ID</th>
                                <th>Full Name</th>
                                <th>Program</th>
                                <th>Year Level</th>
                                <th>Email</th>
                                <th>Status</th>
                            </tr>
                        </thead>

                        <tbody id="studentTableBody">
                            <tr>
                                <td colspan="6">Loading student records...</td>
                            </tr>
                        </tbody>
                    </table>
                    <div class="student-pagination">

                        <span id="studentPageInfo">
                            Showing 0–0 of 0 students
                        </span>

                        <div class="student-pagination-actions">

                            <button
                                type="button"
                                id="studentPrevPage"
                                disabled
                            >
                                Previous
                            </button>

                            <span id="studentPageNumber">Page 1</span>

                            <button
                                type="button"
                                id="studentNextPage"
                                disabled
                            >
                                Next
                            </button>

                        </div>

                    </div>
                </div>

            </div>

        </div>
    `;

    const tableBody =
        document.getElementById("studentTableBody");

    try {

        const result = await api("/students?limit=100&offset=0");

        const students = result.data || [];

        document.getElementById("totalStudents").textContent =
            result.total ?? students.length;

        document.getElementById("enrolledStudents").textContent =
            students.filter(student =>
                student.status === "ENROLLED"
            ).length;

        document.getElementById("leaveStudents").textContent =
            students.filter(student =>
                student.status === "LOA"
            ).length;

        let currentStudentPage = 1;
        const studentsPerPage = 10;

        function renderStudents(studentList) {

            const totalFilteredStudents = studentList.length;
            const totalPages = Math.ceil(
                totalFilteredStudents / studentsPerPage
            );

            if (currentStudentPage > totalPages) {
                currentStudentPage = Math.max(1, totalPages);
            }

            const startIndex =
                (currentStudentPage - 1) * studentsPerPage;

            const endIndex = Math.min(
                startIndex + studentsPerPage,
                totalFilteredStudents
            );

            const displayedStudents = studentList.slice(
                startIndex,
                endIndex
            );

            if (displayedStudents.length === 0) {

                tableBody.innerHTML = `
                    <tr>
                        <td colspan="6">No student records found.</td>
                    </tr>
                `;

            } else {

                tableBody.innerHTML = displayedStudents.map(student => {

                    const fullName = [
                        student.first_name,
                        student.middle_initial
                            ? student.middle_initial + "."
                            : "",
                        student.last_name
                    ].filter(Boolean).join(" ");

                    return `
                        <tr>
                            <td>${student.student_id}</td>
                            <td>${fullName}</td>
                            <td>${student.program_code}</td>
                            <td>Year ${student.year_level}</td>
                            <td>${student.email}</td>
                            <td>${student.status}</td>
                        </tr>
                    `;

                }).join("");

            }

    // Update pagination information
    document.getElementById("studentPageInfo").textContent =
        totalFilteredStudents === 0
            ? "Showing 0–0 of 0 students"
            : `Showing ${startIndex + 1}–${endIndex} of ${totalFilteredStudents} students`;

    document.getElementById("studentPageNumber").textContent =
        `Page ${totalFilteredStudents === 0 ? 1 : currentStudentPage} of ${Math.max(1, totalPages)}`;

    // Update pagination buttons
    document.getElementById("studentPrevPage").disabled =
        currentStudentPage === 1;

    document.getElementById("studentNextPage").disabled =
        currentStudentPage >= totalPages;

}

        // Populate Program Filter
const programFilter =
    document.getElementById("programFilter");

const programs = [...new Map(
    students.map(student => [
        student.program_code,
        student.program_name
    ])
)];

programs.forEach(([code, name]) => {

    const option = document.createElement("option");

    option.value = code;
    option.textContent = name;

    programFilter.appendChild(option);

});

// Populate Status Filter
const statusFilter =
    document.getElementById("statusFilter");

const statuses = [...new Set(
    students.map(student => student.status)
)];

statuses.forEach(status => {

    const option = document.createElement("option");

    option.value = status;
    option.textContent = status;

    statusFilter.appendChild(option);

});

// Apply Search and Filters
function applyStudentFilters() {

    const searchValue =
        document.getElementById("studentSearch")
            .value.toLowerCase().trim();

    const selectedProgram = programFilter.value;
    const selectedYear =
        document.getElementById("yearFilter").value;
    const selectedStatus = statusFilter.value;

    const filteredStudents = students.filter(student => {

        const fullName = [
            student.first_name,
            student.middle_initial,
            student.last_name
        ].filter(Boolean).join(" ").toLowerCase();

        const matchesSearch =
            student.student_id.toLowerCase().includes(searchValue) ||
            fullName.includes(searchValue);

        const matchesProgram =
            !selectedProgram ||
            student.program_code === selectedProgram;

        const matchesYear =
            !selectedYear ||
            String(student.year_level) === selectedYear;

        const matchesStatus =
            !selectedStatus ||
            student.status === selectedStatus;

        return (
            matchesSearch &&
            matchesProgram &&
            matchesYear &&
            matchesStatus
        );

    });

    renderStudents(filteredStudents);

}

// Pagination Button Events
document.getElementById("studentPrevPage")
    .addEventListener("click", function () {

        if (currentStudentPage > 1) {
            currentStudentPage--;
            applyStudentFilters();
        }

    });

document.getElementById("studentNextPage")
    .addEventListener("click", function () {

        currentStudentPage++;
        applyStudentFilters();

    });
// Listen for changes
document.getElementById("studentSearch")
    .addEventListener("input", applyStudentFilters);

programFilter.addEventListener("change", applyStudentFilters);

document.getElementById("yearFilter")
    .addEventListener("change", applyStudentFilters);

statusFilter.addEventListener("change", applyStudentFilters);

// Initial Display
applyStudentFilters();

    } catch (error) {

        console.error("Unable to load student records:", error);

        tableBody.innerHTML = `
            <tr>
                <td colspan="6">Unable to load student records.</td>
            </tr>
        `;

    }

}

// =================================
// ADMIN OFFICER MANAGEMENT
// =================================

async function loadAdminOfficers() {

    const dashboardContent =
        document.getElementById("dashboardContent");

    dashboardContent.innerHTML = `
        <div class="officer-management-page">

            <div class="officer-summary-grid">

                <div class="officer-summary-card">
                    <span>Total Officers</span>
                    <strong id="totalOfficers">—</strong>
                </div>

                <div class="officer-summary-card">
                    <span>Assigned Offices</span>
                    <strong id="totalOffices">—</strong>
                </div>

            </div>

            <div id="addOfficerModal" class="officer-modal" hidden>

                <div class="officer-modal-backdrop"></div>

                <div class="officer-modal-content">

                    <div class="officer-modal-header">
                        <div>
                            <h3>Add New Officer</h3>
                            <p>Create an account and assign an office.</p>
                        </div>

                        <button
                            type="button"
                            id="closeOfficerModal"
                            class="officer-modal-close"
                            aria-label="Close"
                        >
                            &times;
                        </button>
                    </div>

                    <form id="addOfficerForm">

                        <div class="officer-form-grid">

                            <div>
                                <label for="officerFirstName">First Name</label>
                                <input type="text" id="officerFirstName" required>
                            </div>

                            <div>
                                <label for="officerLastName">Last Name</label>
                                <input type="text" id="officerLastName" required>
                            </div>

                            <div>
                                <label for="officerUsername">Username</label>
                                <input
                                    type="text"
                                    id="officerUsername"
                                    minlength="3"
                                    maxlength="50"
                                    required
                                >
                            </div>

                            <div>
                                <label for="officerPassword">Password</label>
                                <input
                                    type="password"
                                    id="officerPassword"
                                    minlength="10"
                                    maxlength="72"
                                    required
                                >
                            </div>

                            <div class="officer-form-full">
                                <label for="officerOffice">Assigned Office</label>
                                <select id="officerOffice" required>
                                    <option value="">Select an office</option>
                                    <option value="library">Library</option>
                                    <option value="accounting">Accounting</option>
                                    <option value="student_affairs">Student Affairs</option>
                                </select>
                            </div>

                        </div>

                        <div class="officer-form-actions">
                            <button type="submit" id="saveOfficerButton">
                                Create Officer
                            </button>

                            <button type="button" id="cancelOfficerButton">
                                Cancel
                            </button>
                        </div>

                    </form>

                </div>

            </div>

            <div id="editOfficerModal" class="officer-modal" hidden>

                <div class="officer-modal-backdrop"></div>

                <div class="officer-modal-content">

                    <div class="officer-modal-header">
                        <div>
                            <h3>Edit Officer</h3>
                            <p>Update officer account information.</p>
                        </div>

                        <button
                            type="button"
                            id="closeEditOfficerModal"
                            class="officer-modal-close"
                            aria-label="Close"
                        >
                            &times;
                        </button>
                    </div>

                    <form id="editOfficerForm">

                        <input type="hidden" id="editOfficerId">

                        <div class="officer-form-grid">

                            <div>
                                <label for="editOfficerFirstName">First Name</label>
                                <input type="text" id="editOfficerFirstName" required>
                            </div>

                            <div>
                                <label for="editOfficerLastName">Last Name</label>
                                <input type="text" id="editOfficerLastName" required>
                            </div>

                            <div>
                                <label for="editOfficerUsername">Username</label>
                                <input
                                    type="text"
                                    id="editOfficerUsername"
                                    minlength="3"
                                    maxlength="50"
                                    required
                                >
                            </div>

                            <div>
                                <label for="editOfficerPassword">New Password</label>
                                <input
                                    type="password"
                                    id="editOfficerPassword"
                                    minlength="10"
                                    maxlength="72"
                                    placeholder="Leave blank to keep current password"
                                >
                            </div>

                            <div class="officer-form-full">
                                <label for="editOfficerOffice">Assigned Office</label>
                                <select id="editOfficerOffice" required>
                                    <option value="">Select an office</option>
                                    <option value="library">Library</option>
                                    <option value="accounting">Accounting</option>
                                    <option value="student_affairs">Student Affairs</option>
                                </select>
                            </div>

                        </div>

                        <div class="officer-form-actions">

                            <button type="submit" id="updateOfficerButton">
                                Save Changes
                            </button>

                            <button type="button" id="cancelEditOfficerButton">
                                Cancel
                            </button>

                        </div>

                    </form>

                </div>

            </div>

            <div class="officer-directory-panel">

                <div class="officer-directory-toolbar">

                    <div>
                        <h3>Officer Directory</h3>
                        <p>
                            Manage clearing officer accounts
                            and office assignments.
                        </p>
                    </div>

                    <button type="button" id="addOfficerButton">
                        + Add Officer
                    </button>

                </div>

                <div class="officer-filters">

                    <input
                        type="search"
                        id="officerSearch"
                        placeholder="Search name or username..."
                    >

                    <select id="officerOfficeFilter">
                        <option value="">All Offices</option>
                    </select>

                </div>

                <div class="officer-table-wrapper">

                    <table class="officer-table">

                        <thead>
                            <tr>
                                <th>ID</th>
                                <th>Officer Name</th>
                                <th>Username</th>
                                <th>Office</th>
                                <th class="officer-actions-column">Actions</th>
                            </tr>
                        </thead>

                        <tbody id="officerTableBody">
                            <tr>
                                <td colspan="5">
                                    Loading officer records...
                                </td>
                            </tr>
                        </tbody>

                    </table>

                </div>

            </div>

        </div>
    `;

    const tableBody =
        document.getElementById("officerTableBody");
    
    const addOfficerButton =
        document.getElementById("addOfficerButton");

    const addOfficerModal =
        document.getElementById("addOfficerModal");

    addOfficerButton.addEventListener("click", function () {

        addOfficerModal.hidden = false;

    });

    const closeOfficerModal =
        document.getElementById("closeOfficerModal");

    const cancelOfficerButton =
        document.getElementById("cancelOfficerButton");

    const officerModalBackdrop =
        document.querySelector(".officer-modal-backdrop");

    function closeAddOfficerModal() {
        addOfficerModal.hidden = true;
    }

    closeOfficerModal.addEventListener(
        "click",
        closeAddOfficerModal
    );

    cancelOfficerButton.addEventListener(
        "click",
        closeAddOfficerModal
    );

    officerModalBackdrop.addEventListener(
        "click",
        closeAddOfficerModal
    );

    // CLOSE EDIT OFFICER MODAL

    const editOfficerModal =
        document.getElementById("editOfficerModal");

    const closeEditOfficerModal =
        document.getElementById("closeEditOfficerModal");

    const cancelEditOfficerButton =
        document.getElementById("cancelEditOfficerButton");

    function closeEditOfficerForm() {
        editOfficerModal.hidden = true;
    }

    closeEditOfficerModal.addEventListener(
        "click",
        closeEditOfficerForm
    );

    cancelEditOfficerButton.addEventListener(
        "click",
        closeEditOfficerForm
    );

    editOfficerModal.querySelector(".officer-modal-backdrop")
        .addEventListener("click", closeEditOfficerForm);
    
    // UPDATE OFFICER ACCOUNT

    const editOfficerForm =
        document.getElementById("editOfficerForm");

    editOfficerForm.addEventListener("submit", async function (event) {

        event.preventDefault();

        const officerId =
            document.getElementById("editOfficerId").value;

        const officerData = {
            firstname: document.getElementById("editOfficerFirstName").value.trim(),
            lastname: document.getElementById("editOfficerLastName").value.trim(),
            username: document.getElementById("editOfficerUsername").value.trim(),
            office: document.getElementById("editOfficerOffice").value
        };

        const newPassword =
            document.getElementById("editOfficerPassword").value;

        if (newPassword) {
            officerData.password = newPassword;
        }

        const updateOfficerButton =
            document.getElementById("updateOfficerButton");

        updateOfficerButton.disabled = true;
        updateOfficerButton.textContent = "Saving...";

        try {

            await api(`/admin/officers/${officerId}`, {

                method: "PATCH",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify(officerData)

            });

            showNotification("Officer account updated successfully!", "success");

            closeEditOfficerForm();

            loadAdminOfficers();

        } catch (error) {

            console.error("Unable to update officer:", error);

            showNotification(
                error.message || "Unable to update officer account.",
                "error"
            );

        }

        finally {
            updateOfficerButton.disabled = false;
            updateOfficerButton.textContent = "Save Changes";
        }

    });

    const addOfficerForm =
        document.getElementById("addOfficerForm");

    addOfficerForm.addEventListener("submit", async function (event) {

        event.preventDefault();

        const officerData = {
            firstname: document.getElementById("officerFirstName").value.trim(),
            lastname: document.getElementById("officerLastName").value.trim(),
            username: document.getElementById("officerUsername").value.trim(),
            password: document.getElementById("officerPassword").value,
            office: document.getElementById("officerOffice").value
        };

    const saveOfficerButton =
        document.getElementById("saveOfficerButton");

    saveOfficerButton.disabled = true;
    saveOfficerButton.textContent = "Creating...";

    try {

        await api("/admin/officers", {
            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify(officerData)
        });

        showNotification("Officer account created successfully!", "success");

        closeAddOfficerModal();

        loadAdminOfficers();

    } catch (error) {

        console.error("Unable to create officer:", error);

        showNotification(
            error.message || "Unable to create officer account.",
            "error"
        );

    }

    finally {
        saveOfficerButton.disabled = false;
        saveOfficerButton.textContent = "Create Officer";
    }

});

    try {

        const result = await api(
            "/officers?limit=100&offset=0"
        );

        const officers = result.data || [];

        document.getElementById("totalOfficers").textContent =
            result.total ?? officers.length;

        const offices = [
            ...new Set(
                officers.map(officer => officer.office)
                    .filter(Boolean)
            )
        ];

        document.getElementById("totalOffices").textContent =
            offices.length;

        const officeFilter =
            document.getElementById("officerOfficeFilter");

        offices.forEach(office => {

            const option = document.createElement("option");

            option.value = office;
            option.textContent = office;

            officeFilter.appendChild(option);

        });

        function renderOfficers(officerList) {

            if (officerList.length === 0) {

                tableBody.innerHTML = `
                    <tr>
                        <td colspan="5">
                            No officer records found.
                        </td>
                    </tr>
                `;

                return;
            }

            tableBody.innerHTML = officerList.map(officer => {

                const fullName = [
                    officer.firstname,
                    officer.lastname
                ].filter(Boolean).join(" ");

                return `
                    <tr>
                        <td>CO${String(officer.id).padStart(3, "0")}</td>
                        <td>${fullName}</td>
                        <td>${officer.username}</td>
                        <td>${officer.office}</td>
                        <td class="officer-actions-column">
                            <div class="officer-action-buttons">
                                <button
                                    type="button"
                                    class="edit-officer-button"
                                    data-officer-id="${officer.id}"
                                >
                                    Edit
                                </button>

                                <button
                                    type="button"
                                    class="delete-officer-button"
                                    data-officer-id="${officer.id}"
                                >
                                    Delete
                                </button>
                            </div>
                        </td>
                    </tr>
                `;

            }).join("");

            // EDIT OFFICER BUTTONS
            document.querySelectorAll(".edit-officer-button")
                .forEach(button => {

                    button.addEventListener("click", function () {

                        const officerId = Number(this.dataset.officerId);

                        const officer = officerList.find(
                            item => item.id === officerId
                        );

                        if (!officer) return;

                        document.getElementById("editOfficerId").value =
                            officer.id;

                        document.getElementById("editOfficerFirstName").value =
                            officer.firstname || "";

                        document.getElementById("editOfficerLastName").value =
                            officer.lastname || "";

                        document.getElementById("editOfficerUsername").value =
                            officer.username || "";

                        document.getElementById("editOfficerPassword").value = "";

                        document.getElementById("editOfficerOffice").value =
                            officer.office || "";

                        editOfficerModal.hidden = false;

                    });

                });
            
            // DELETE OFFICER BUTTONS

            document.querySelectorAll(".delete-officer-button")
                .forEach(button => {
                    button.addEventListener("click", async function () {

                        const officerId = Number(this.dataset.officerId);

                        const officer = officerList.find(
                            item => item.id === officerId
                        );

                        const confirmed = confirm(
                            `Are you sure you want to delete the account of ${officer.firstname} ${officer.lastname}?\n\nTheir office clearance records will be preserved.`
                        );

                        if (!confirmed) return;

                        const deleteButton = this;

                        deleteButton.disabled = true;
                        deleteButton.textContent = "Deleting...";

                        try {
                            await api(`/admin/officers/${officerId}`, {
                                method: "DELETE"
                            });

                            showNotification("Officer account deleted successfully!", "success");

                            loadAdminOfficers();

                        } catch (error) {
                            console.error("Unable to delete officer:", error);

                            showNotification(
                                error.message || "Unable to delete officer account.",
                                "error"
                            );

                        } finally {
                            deleteButton.disabled = false;
                            deleteButton.textContent = "Delete";
                        }

                    });
                });

        }

        function applyOfficerFilters() {

            const searchValue =
                document.getElementById("officerSearch")
                    .value.toLowerCase().trim();

            const selectedOffice = officeFilter.value;

            const filteredOfficers = officers.filter(officer => {

                const fullName = [
                    officer.firstname,
                    officer.lastname
                ].filter(Boolean).join(" ").toLowerCase();

                const matchesSearch =
                    fullName.includes(searchValue) ||
                    officer.username.toLowerCase().includes(searchValue);

                const matchesOffice =
                    !selectedOffice ||
                    officer.office === selectedOffice;

                return matchesSearch && matchesOffice;

            });

            renderOfficers(filteredOfficers);

        }

        document.getElementById("officerSearch")
            .addEventListener("input", applyOfficerFilters);

        officeFilter.addEventListener(
            "change",
            applyOfficerFilters
        );

        applyOfficerFilters();

    } catch (error) {

        console.error(
            "Unable to load officer records:",
            error
        );

        tableBody.innerHTML = `
            <tr>
                <td colspan="5">
                    Unable to load officer records.
                </td>
            </tr>
        `;

    }

}

function renderOfficeClearanceCards(offices) {
    return Object.entries(offices || {})
        .map(([office, details]) => {
            const status = details.status || "UNKNOWN";
            const statusClass = status.toLowerCase().replace(/[^a-z0-9-]/g, "");
            return `
                <div class="clearance-office-item">
                    <div class="office-icon-badge">
                        <img src="${officeIconSrc(office)}" alt="" width="18" height="18">
                    </div>
                    <div class="office-clearance-details">
                        <h4>${escapeHTML(office.replace(/_/g, " "))}</h4>
                        <p>${escapeHTML(details.reason || "No remarks provided.")}</p>
                    </div>
                    <span class="status-badge status-${statusClass}">
                        <img class="status-badge-icon" src="${statusIconSrc(statusClass)}" alt="">
                        ${escapeHTML(status)}
                    </span>
                </div>
            `;
        })
        .join("");
}


function goToStudentSection(label, fallbackId) {
    const button = [...document.querySelectorAll(".nav-button")]
        .find(item => item.textContent.includes(label));
    if (button) button.click();
    else showSection(fallbackId);
}

async function loadStudentDashboard() {
    const dashboardContent = document.getElementById("dashboardContent");
    const user = JSON.parse(sessionStorage.getItem(USER_KEY) || "{}");

    dashboardContent.innerHTML = `
        <div class="student-dashboard page-fade-in">
            <div class="student-welcome-card">
                <p class="welcome-eyebrow">Student portal</p>
                <h2>Welcome, ${escapeHTML(userDisplayName(user))}!</h2>
                <p class="student-welcome-text">Loading your clearance overview...</p>
            </div>
        </div>
    `;

    let clearance = null;
    let deadline = null;

    try {
        clearance = await api("/students/me/clearance");
    } catch (_error) {
        clearance = null;
    }

    try {
        deadline = await api("/deadline");
    } catch (_error) {
        deadline = null;
    }

    const overall = clearance?.overall || "UNKNOWN";
    const overallClass = overall.toLowerCase().replace(/[^a-z0-9-]/g, "");
    const offices = clearance?.offices || {};
    const officeEntries = Object.entries(offices);
    const clearedCount = officeEntries.filter(([, details]) => details.status === "CLEARED").length;
    const holdCount = officeEntries.filter(([, details]) => details.status === "HOLD").length;
    const totalOffices = officeEntries.length || 4;
    const progressPct = Math.round((clearedCount / totalOffices) * 100);

    dashboardContent.innerHTML = `
        <div class="student-dashboard page-fade-in">

            <div class="student-welcome-card">
                <div class="student-welcome-copy">
                    <p class="welcome-eyebrow">Student portal</p>
                    <h2>Welcome, ${escapeHTML(userDisplayName(user))}!</h2>
                    <p class="student-welcome-text">
                        Track office approvals, clear holds, and issue a QR slip once your overall status is CLEARED.
                    </p>
                    <div class="student-welcome-actions">
                        <button type="button" class="btn-primary" id="goToMyClearance">
                            Open My Clearance
                            <img src="/assets/arrow-right.svg" alt="" width="14" height="14" class="btn-inline-icon">
                        </button>
                        <button type="button" class="btn-secondary" id="goToProfile">
                            View Profile
                        </button>
                    </div>
                </div>
                <div class="student-overall-chip status-${escapeHTML(overallClass)}">
                    <img src="${statusIconSrc(overallClass)}" alt="" width="18" height="18">
                    <div>
                        <span>Overall status</span>
                        <strong>${escapeHTML(overall)}</strong>
                    </div>
                </div>
            </div>

            <div class="student-stat-grid">
                <div class="student-stat-card">
                    <div class="student-stat-icon">
                        <img src="/assets/status-approved.svg" alt="">
                    </div>
                    <div>
                        <span class="student-stat-label">Offices cleared</span>
                        <strong class="student-stat-value">${clearedCount}/${totalOffices}</strong>
                    </div>
                </div>
                <div class="student-stat-card">
                    <div class="student-stat-icon hold">
                        <img src="/assets/status-rejected.svg" alt="">
                    </div>
                    <div>
                        <span class="student-stat-label">On hold</span>
                        <strong class="student-stat-value">${holdCount}</strong>
                    </div>
                </div>
                <div class="student-stat-card">
                    <div class="student-stat-icon">
                        <img src="/assets/status-pending.svg" alt="">
                    </div>
                    <div>
                        <span class="student-stat-label">Progress</span>
                        <strong class="student-stat-value">${progressPct}%</strong>
                    </div>
                </div>
                <div class="student-stat-card">
                    <div class="student-stat-icon">
                        <img src="/assets/feature-qr-verification.svg" alt="">
                    </div>
                    <div>
                        <span class="student-stat-label">Clearance deadline</span>
                        <strong class="student-stat-value">${escapeHTML(deadline?.deadline || "N/A")}</strong>
                    </div>
                </div>
            </div>

            <div class="student-dashboard-panels">
                <section class="student-panel">
                    <div class="student-panel-heading">
                        <div>
                            <h3>Office clearance</h3>
                            <p>Current standing for each office</p>
                        </div>
                        <button type="button" class="btn-secondary btn-small" id="refreshClearanceNav">
                            View details
                        </button>
                    </div>
                    <div class="student-office-progress">
                        ${officeEntries.length ? officeEntries.map(([office, details]) => {
                            const status = details.status || "UNKNOWN";
                            const statusClass = status.toLowerCase().replace(/[^a-z0-9-]/g, "");
                            return `
                                <div class="student-office-row">
                                    <div class="office-icon-badge">
                                        <img src="${officeIconSrc(office)}" alt="" width="18" height="18">
                                    </div>
                                    <div class="student-office-copy">
                                        <strong>${escapeHTML(office.replace(/_/g, " "))}</strong>
                                        <span>${escapeHTML(details.reason || (status === "CLEARED" ? "No issues on record." : "Needs attention."))}</span>
                                    </div>
                                    <span class="status-badge status-${statusClass}">
                                        <img class="status-badge-icon" src="${statusIconSrc(statusClass)}" alt="">
                                        ${escapeHTML(status)}
                                    </span>
                                </div>
                            `;
                        }).join("") : `
                            <p class="student-empty-note">Clearance details are not available yet. Open My Clearance to retry.</p>
                        `}
                    </div>
                </section>

                <section class="student-panel">
                    <div class="student-panel-heading">
                        <div>
                            <h3>Quick actions</h3>
                            <p>Jump to the tools you need most</p>
                        </div>
                    </div>
                    <div class="student-quick-actions">
                        <button type="button" class="student-action-card" id="quickClearance">
                            <img src="/assets/feature-office-approval.svg" alt="">
                            <strong>My Clearance</strong>
                            <span>Review office status and issue a slip</span>
                        </button>
                        <button type="button" class="student-action-card" id="quickHistory">
                            <img src="/assets/status-completed.svg" alt="">
                            <strong>Clearance History</strong>
                            <span>Look back at previous clearance cycles</span>
                        </button>
                        <button type="button" class="student-action-card" id="quickProfile">
                            <img src="/assets/role-student.svg" alt="">
                            <strong>My Profile</strong>
                            <span>Update account details and password</span>
                        </button>
                    </div>
                    ${deadline ? `
                        <div class="student-deadline-note">
                            <img src="/assets/shield-check.svg" alt="" width="16" height="16">
                            <div>
                                <strong>Deadline reminder</strong>
                                <p>
                                    Complete clearance by <strong>${escapeHTML(deadline.deadline)}</strong>
                                    (${escapeHTML(String(deadline.working_days))} working days from ${escapeHTML(deadline.from_date)}).
                                </p>
                            </div>
                        </div>
                    ` : ""}
                </section>
            </div>
        </div>
    `;

    document.getElementById("goToMyClearance").onclick = () => goToStudentSection("My Clearance", "clearance");
    document.getElementById("goToProfile").onclick = () => goToStudentSection("My Profile", "profile");
    document.getElementById("refreshClearanceNav").onclick = () => goToStudentSection("My Clearance", "clearance");
    document.getElementById("quickClearance").onclick = () => goToStudentSection("My Clearance", "clearance");
    document.getElementById("quickHistory").onclick = () => goToStudentSection("Clearance History", "history");
    document.getElementById("quickProfile").onclick = () => goToStudentSection("My Profile", "profile");
}


async function loadStudentClearance() {
    const dashboardContent = document.getElementById("dashboardContent");
    dashboardContent.innerHTML = `<div class="staff-clearance-page"><p>Loading your clearance...</p></div>`;

    try {
        const data = await api("/students/me/clearance");
        const overallClass = (data.overall || "unknown").toLowerCase();
        const canIssue = data.overall === "CLEARED";

        dashboardContent.innerHTML = `
            <div class="staff-clearance-page">
                <div class="staff-clearance-result">
                    <div class="student-clearance-info">
                        <div class="student-info-main">
                            <div class="student-info-avatar">${escapeHTML((data.name || "S").charAt(0).toUpperCase())}</div>
                            <div>
                                <h3>${escapeHTML(data.name || "Student")}</h3>
                                <span class="student-id-label">${escapeHTML(data.student_id || "")}</span>
                            </div>
                        </div>
                        <div class="student-info-details">
                            <div><span>Program</span><strong>${escapeHTML(data.program_name || data.program_code || "N/A")}</strong></div>
                            <div><span>Year Level</span><strong>${escapeHTML(data.year_level ?? "N/A")}</strong></div>
                        </div>
                    </div>

                    <div class="overall-clearance-status">
                        <div class="overall-status-info">
                            <div class="overall-status-icon">
                                <img src="${statusIconSrc(overallClass)}" alt="" width="18" height="18">
                            </div>
                            <div>
                                <h3>Overall Clearance</h3>
                                <p>Current standing across all offices</p>
                            </div>
                        </div>
                        <span class="overall-status-badge status-${escapeHTML(overallClass)}">
                            <img class="status-badge-icon" src="${statusIconSrc(overallClass)}" alt="">
                            ${escapeHTML(data.overall || "UNKNOWN")}
                        </span>
                    </div>

                    <div class="clearance-office-list">
                        <h3>Office Clearance Status</h3>
                        ${renderOfficeClearanceCards(data.offices)}
                    </div>

                    <div class="monitoring-table-panel" style="margin-top:1rem;">
                        <div class="monitoring-table-heading">
                            <div>
                                <h3>Clearance Slip</h3>
                                <p>${canIssue
                                    ? "Your clearance is complete. Issue a verifiable QR slip."
                                    : "A slip can be issued only when overall status is CLEARED."}</p>
                            </div>
                        </div>
                        <div style="padding:1rem;">
                            <button type="button" class="btn-primary" id="issueSlipButton" ${canIssue ? "" : "disabled"}>
                                Issue QR Clearance Slip
                            </button>
                            <div id="slipResult" style="margin-top:1rem;"></div>
                        </div>
                    </div>
                </div>
            </div>
        `;

        const issueButton = document.getElementById("issueSlipButton");
        if (issueButton && canIssue) {
            issueButton.onclick = async () => {
                const box = document.getElementById("slipResult");
                issueButton.disabled = true;
                issueButton.textContent = "Issuing...";
                try {
                    const slip = await api("/slips/issue", { method: "POST", body: "{}" });
                    const qrUrl = `https://api.qrserver.com/v1/create-qr-code/?size=220x220&data=${encodeURIComponent(slip.code)}`;
                    box.innerHTML = `
                        <div class="welcome-card">
                            <img alt="Clearance QR" src="${qrUrl}" width="220" height="220" />
                            <p><strong>Code:</strong> ${escapeHTML(slip.code)}</p>
                            <p>Expires: ${escapeHTML(slip.expires_at || "N/A")}</p>
                        </div>
                    `;
                    showNotification("Clearance slip issued.", "success");
                } catch (error) {
                    box.innerHTML = `<p class="error-message">${escapeHTML(error.message)}</p>`;
                    showNotification(error.message, "error");
                } finally {
                    issueButton.disabled = false;
                    issueButton.textContent = "Issue QR Clearance Slip";
                }
            };
        }
    } catch (error) {
        dashboardContent.innerHTML = `
            <div class="welcome-card">
                <h2>Unable to load clearance</h2>
                <p class="error-message">${escapeHTML(error.message)}</p>
            </div>
        `;
    }
}


async function loadDeadlineView() {
    const dashboardContent = document.getElementById("dashboardContent");
    dashboardContent.innerHTML = `<div class="welcome-card"><p>Loading clearance deadline...</p></div>`;

    try {
        const data = await api("/deadline");
        const skipped = (data.skipped_days || [])
            .map(day => `<li>${escapeHTML(day.date)} — ${escapeHTML(day.reason)}</li>`)
            .join("") || "<li>None</li>";

        dashboardContent.innerHTML = `
            <div class="admin-settings-page">
                <div class="monitoring-table-panel">
                    <div class="monitoring-table-heading">
                        <div>
                            <h3>Clearance Deadline</h3>
                            <p>Computed from Nager.Date holidays, skipping weekends and PH holidays.</p>
                        </div>
                    </div>
                    <div class="profile-card-body">
                        <div class="profile-info-item"><span>From date</span><strong>${escapeHTML(data.from_date)}</strong></div>
                        <div class="profile-info-item"><span>Working days</span><strong>${escapeHTML(data.working_days)}</strong></div>
                        <div class="profile-info-item"><span>Deadline</span><strong>${escapeHTML(data.deadline)}</strong></div>
                        <div class="profile-info-item"><span>Skipped days</span><strong><ul style="margin:0;padding-left:1.1rem;">${skipped}</ul></strong></div>
                    </div>
                </div>
            </div>
        `;
    } catch (error) {
        dashboardContent.innerHTML = `
            <div class="welcome-card">
                <h2>Deadline unavailable</h2>
                <p class="error-message">${escapeHTML(error.message)}</p>
            </div>
        `;
    }
}


async function loadVerifySlipView() {
    const dashboardContent = document.getElementById("dashboardContent");
    dashboardContent.innerHTML = `
        <div class="staff-clearance-page">
            <div class="monitoring-table-panel staff-search-panel">
                <div class="staff-search-heading">
                    <div>
                        <h3>Verify Clearance Slip</h3>
                        <p>Paste the slip code from a student's QR code.</p>
                    </div>
                </div>
                <form id="verifySlipForm" class="staff-search-form">
                    <div class="form-group">
                        <label for="verifySlipCode">Slip code</label>
                        <input type="text" id="verifySlipCode" placeholder="Paste slip code" required>
                    </div>
                    <button type="submit" class="btn-primary staff-search-button">Verify</button>
                </form>
                <div id="verifySlipResult"></div>
            </div>
        </div>
    `;

    document.getElementById("verifySlipForm").addEventListener("submit", async (event) => {
        event.preventDefault();
        const code = document.getElementById("verifySlipCode").value.trim();
        const result = document.getElementById("verifySlipResult");
        result.innerHTML = "<p>Verifying...</p>";
        try {
            const data = await api("/slips/verify", {
                method: "POST",
                body: JSON.stringify({ code })
            });
            if (!data.valid) {
                result.innerHTML = `<p class="error-message">${escapeHTML(data.reason || "Invalid or expired slip.")}</p>`;
                return;
            }
            result.innerHTML = `
                <div class="staff-clearance-result">
                    <p><strong>Valid slip</strong> for ${escapeHTML(data.student_id || "")}</p>
                    <p>Overall: ${escapeHTML(data.overall || data.clearance?.overall || "N/A")}</p>
                    <pre class="welcome-card" style="white-space:pre-wrap;">${escapeHTML(JSON.stringify(data, null, 2))}</pre>
                </div>
            `;
        } catch (error) {
            result.innerHTML = `<p class="error-message">${escapeHTML(error.message)}</p>`;
        }
    });
}


function showSection(sectionId) {

    const section = sectionDescriptions[sectionId];

    if (!section) return;

    const pageHeading = document.querySelector(".page-heading");

    if (sectionId === "reports" && section.heading === "Reports") {
        pageHeading.hidden = true;
    } else {
        pageHeading.hidden = false;

        document.getElementById("pageTitle").textContent =
            section.heading;

        document.getElementById("pageDescription").textContent =
            section.description;
    }

    const dashboardContent =
        document.getElementById("dashboardContent");

    const user = JSON.parse(
        sessionStorage.getItem(USER_KEY) || "{}"
    );

    if (sectionId === "clearance" && user.role === "student") {
        loadStudentClearance();
        return;
    }

    if (sectionId === "clearance" && user.role === "staff") {
        loadStaffClearance();
        return;
    }

    if (sectionId === "staff" && user.role === "staff") {
        loadStaffOfficeDesk();
        return;
    }

    if (sectionId === "reports" && (user.role === "staff" || user.role === "admin")) {
        loadAdminReports();
        return;
    }

    if (sectionId === "deadline") {
        loadDeadlineView();
        return;
    }

    if (sectionId === "verify") {
        loadVerifySlipView();
        return;
    }

    if (sectionId === "dashboard") {
        if (user.role === "admin") {
            loadAdminDashboard();
            return;
        }
        if (user.role === "student") {
            loadStudentDashboard();
            return;
        }
    }

    // Load Admin Student Records
    if (sectionId === "students") {

        const user = JSON.parse(
            sessionStorage.getItem(USER_KEY) || "{}"
        );

        if (user.role === "admin") {
            loadAdminStudents();
            return;
        }
    }

    // Load Admin Officer Management
    if (sectionId === "officers") {

        const user = JSON.parse(
            sessionStorage.getItem(USER_KEY) || "{}"
        );

        if (user.role === "admin") {
            loadAdminOfficers();
            return;
        }
    }

    // Load Admin Clearance Monitoring
    if (sectionId === "monitoring") {

        const user = JSON.parse(
            sessionStorage.getItem(USER_KEY) || "{}"
        );

        if (user.role === "admin") {
            loadAdminMonitoring();
            return;
        }
    }

    if (sectionId === "profile") {

        const user = JSON.parse(
            sessionStorage.getItem(USER_KEY) || "{}"
        );

        const fullName = [
            user.firstname,
            user.lastname
        ].filter(Boolean).join(" ") || "Administrator";

        dashboardContent.innerHTML = `
            <div class="admin-profile-page">

                <div class="profile-card">

                    <div class="profile-card-header">
                        <div class="profile-avatar-large"
                             id="profilePageInitial">
                            A
                        </div>

                        <div>
                            <h2 id="profilePageName"></h2>
                            <p>Administrator Account</p>
                        </div>
                    </div>

                    <div class="profile-card-body">

                        <h3>Account Information</h3>

                        <div class="profile-info-item">
                            <span>Full Name</span>
                            <strong id="profileFullName"></strong>
                        </div>

                        <div class="profile-info-item">
                            <span>Account Role</span>
                            <strong id="profileRole"></strong>
                        </div>

                        <div class="profile-info-item">
                            <span>Account Type</span>
                            <strong>System Administrator</strong>
                        </div>

                    </div>

                </div>

            </div>
        `;

        document.getElementById("profilePageInitial").textContent =
            fullName.charAt(0).toUpperCase();

        document.getElementById("profilePageName").textContent =
            fullName;

        document.getElementById("profileFullName").textContent =
            fullName;

        document.getElementById("profileRole").textContent =
            user.role === "admin" ? "Administrator" : user.role;

        return;
    }

    // Load Admin Settings
    if (sectionId === "settings") {

        const user = JSON.parse(
            sessionStorage.getItem(USER_KEY) || "{}"
        );

        if (user.role === "admin") {
            dashboardContent.innerHTML = `
                <div class="admin-settings-page">

                    <div class="monitoring-table-panel">
                        <div class="monitoring-table-heading">
                            <div>
                                <h3>System Information</h3>
                                <p>View information about the DNSC e-Clearance Hub.</p>
                            </div>
                        </div>

                        <div class="profile-card-body">

                            <div class="profile-info-item">
                                <span>System Name</span>
                                <strong>DNSC e-Clearance Hub</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>Account Type</span>
                                <strong>System Administrator</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>System Status</span>
                                <strong>Connected</strong>
                            </div>

                        </div>
                    </div>

                    <div class="monitoring-table-panel">
                        <div class="monitoring-table-heading">
                            <div>
                                <h3>Administrator Account</h3>
                                <p>View your administrator account information.</p>
                            </div>
                        </div>

                        <div class="profile-card-body">

                            <div class="profile-info-item">
                                <span>Full Name</span>
                                <strong>${user.firstname || ""} ${user.lastname || ""}</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>Username</span>
                                <strong>${user.username || "Not available"}</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>Role</span>
                                <strong>Administrator</strong>
                            </div>

                        </div>
                    </div>

                    <div class="monitoring-table-panel">
                        <div class="monitoring-table-heading">
                            <div>
                                <h3>Security & Session</h3>
                                <p>Manage your current administrator session.</p>
                            </div>
                        </div>

                        <div class="profile-card-body">
                            <div class="profile-info-item">
                                <span>Session Status</span>
                                <strong>Active</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>Account Role</span>
                                <strong>Administrator</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>Authentication</span>
                                <strong>Login Required</strong>
                            </div>

                            <button
                                type="button"
                                class="btn-primary"
                                onclick="logout()"
                            >
                                Log Out
                            </button>
                        </div>
                    </div>

                    <div class="monitoring-table-panel">
                        <div class="monitoring-table-heading">
                            <div>
                                <h3>Clearance Configuration</h3>
                                <p>View the current clearance deadline and schedule.</p>
                            </div>
                        </div>

                        <div class="profile-card-body">
                            <div class="profile-info-item">
                                <span>Start Date</span>
                                <strong id="settingsDeadlineStart">Loading...</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>Working Days</span>
                                <strong id="settingsWorkingDays">Loading...</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>Clearance Deadline</span>
                                <strong id="settingsDeadlineDate">Loading...</strong>
                            </div>

                            <div class="profile-info-item">
                                <span>Skipped Days</span>
                                <strong id="settingsSkippedDays">Loading...</strong>
                            </div>
                        </div>
                    </div>

                    <div class="monitoring-table-panel">
                        <div class="monitoring-table-heading">
                            <div>
                                <h3>Registrar Sync</h3>
                                <p>Pull the official student masterlist from the Registrar API.</p>
                            </div>
                        </div>
                        <div class="profile-card-body">
                            <button type="button" class="btn-primary" id="syncRegistrarButton">
                                Sync Registrar Now
                            </button>
                            <p id="syncRegistrarResult" style="margin-top:.75rem;"></p>
                        </div>
                    </div>

                </div>
            `;

            loadAdminDeadlineSettings();

            const syncButton = document.getElementById("syncRegistrarButton");
            if (syncButton) {
                syncButton.onclick = async () => {
                    const result = document.getElementById("syncRegistrarResult");
                    syncButton.disabled = true;
                    syncButton.textContent = "Syncing...";
                    result.textContent = "";
                    try {
                        const data = await api("/admin/sync-registrar", { method: "POST" });
                        result.textContent = `Synced ${data.students_synced} students.`;
                        showNotification("Registrar sync completed.", "success");
                    } catch (error) {
                        result.innerHTML = `<span class="error-message">${escapeHTML(error.message)}</span>`;
                        showNotification(error.message, "error");
                    } finally {
                        syncButton.disabled = false;
                        syncButton.textContent = "Sync Registrar Now";
                    }
                };
            }

            return;
        }
    }

    dashboardContent.innerHTML = `
        <div class="welcome-card">
            <h2 id="welcomeHeading"></h2>
            <p id="welcomeMessage"></p>
        </div>
    `;

    document.getElementById("welcomeHeading").textContent =
        section.heading;

    document.getElementById("welcomeMessage").textContent =
        section.message;
}

async function loadAdminDeadlineSettings() {

    const startDate = document.getElementById("settingsDeadlineStart");
    const workingDays = document.getElementById("settingsWorkingDays");
    const deadlineDate = document.getElementById("settingsDeadlineDate");
    const skippedDays = document.getElementById("settingsSkippedDays");

    try {
        const data = await api("/deadline");

        startDate.textContent = data.from_date;
        workingDays.textContent = data.working_days;
        deadlineDate.textContent = data.deadline;

        skippedDays.textContent = data.skipped_days
            .map(day => `${day.date} - ${day.reason}`)
            .join(", ");

    } catch (error) {

        startDate.textContent = "Unavailable";
        workingDays.textContent = "Unavailable";
        deadlineDate.textContent = "Unavailable";
        skippedDays.textContent = "Unable to retrieve";

        console.error("Failed to load clearance deadline:", error);
    }
}



// =================================
// 9. LOGOUT FUNCTION
// =================================

function clearSession() {
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(USER_KEY);
}


function showLoginScreen() {
    appPage.hidden = true;
    loginPage.hidden = false;
    loginForm.reset();
    errorMessage.textContent = "";
    passwordInput.type = "password";
    togglePassword.setAttribute("aria-label", "Show password");
    togglePassword.innerHTML = `<img src="/assets/eye.png" alt="" width="18" height="18">`;
}


async function logout() {
    const token = sessionStorage.getItem(TOKEN_KEY);
    if (token) {
        try {
            await api("/auth/logout", { method: "POST" });
        } catch (_error) {
            // Local logout still proceeds even if the revoke call fails.
        }
    }

    clearSession();
    showLoginScreen();
}


// =================================
// 10. PASSWORD VISIBILITY
// =================================

togglePassword.addEventListener("click", function () {

    if (passwordInput.type === "password") {

        passwordInput.type = "text";
        togglePassword.setAttribute("aria-label", "Hide password");
        togglePassword.innerHTML = `<img src="/assets/eye.png" alt="" width="18" height="18">`;

    } else {

        passwordInput.type = "password";
        togglePassword.setAttribute("aria-label", "Show password");
        togglePassword.innerHTML = `<img src="/assets/eye.png" alt="" width="18" height="18">`;

    }

});


// =================================
// 11. LOGIN FORM SUBMISSION
// =================================

loginForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const username = usernameInput.value.trim();
    const password = passwordInput.value;

    errorMessage.textContent = "";

    if (!username || !password.trim()) {

        errorMessage.textContent =
            "Enter username and password.";

        return;
    }

    const loginButton = loginForm.querySelector(
        'button[type="submit"]'
    );

    loginButton.disabled = true;
    loginButton.textContent = "Logging in...";

    try {

        await login(username, password);

    } catch (error) {

        errorMessage.textContent =
            error.message === "Failed to fetch"
                ? "Cannot reach Hub. Please check your connection."
                : error.message;

    } finally {

        loginButton.disabled = false;
        loginButton.innerHTML = 'Log In <span>→</span>';

    }

});


// =================================
// 12. LOGOUT BUTTON EVENT
// =================================

logoutButton.addEventListener("click", logout);

// =================================
// PROFILE DROPDOWN
// =================================

const profileMenuButton =
    document.getElementById("profileMenuButton");

const profileDropdown =
    document.getElementById("profileDropdown");

profileMenuButton.addEventListener("click", function (event) {

    event.stopPropagation();

    const isOpen = !profileDropdown.hidden;

    profileDropdown.hidden = isOpen;

    profileMenuButton.setAttribute(
        "aria-expanded",
        String(!isOpen)
    );

});

// Close dropdown when clicking outside
document.addEventListener("click", function (event) {

    if (!event.target.closest(".profile-menu-container")) {

        profileDropdown.hidden = true;

        profileMenuButton.setAttribute(
            "aria-expanded",
            "false"
        );

    }

});

// Open My Profile page
const myProfileButton =
    document.getElementById("myProfileButton");

myProfileButton.addEventListener("click", function () {

    profileDropdown.hidden = true;

    profileMenuButton.setAttribute(
        "aria-expanded",
        "false"
    );

    showSection("profile");

});

// =================================
// 13. RESTORE EXISTING SESSION
// =================================

function restoreSession() {

    const token = sessionStorage.getItem(TOKEN_KEY);
    const savedUser = sessionStorage.getItem(USER_KEY);

    if (!token || !savedUser) {
        return;
    }

    try {

        const user = JSON.parse(savedUser);

        if (!user || !roleTabs[user.role]) {
            logout();
            return;
        }

        showDashboard(user);

    } catch (error) {

        logout();

    }

}

async function loadOfficeStudentRecords(page = 1) {

    const tableContainer =
        document.getElementById("officeStudentTable");

    try {

        const result = await api("/students?limit=100&offset=0");

        const students = result.data || [];

        const officeStudentsPerPage = 10;
        const totalOfficeStudentPages = Math.max(
            1,
            Math.ceil(students.length / officeStudentsPerPage)
        );

        let currentOfficeStudentPage = Math.min(
            Math.max(page, 1),
            totalOfficeStudentPages
        );

        tableContainer.innerHTML = `
            <div class="student-table-wrapper">
                <table class="student-records-table">

                    <thead>
                        <tr>
                            <th>Student ID</th>
                            <th>Full Name</th>
                            <th>Program</th>
                            <th>Year Level</th>
                            <th>Student Status</th>
                            <th>Action</th>
                        </tr>
                    </thead>

                    <tbody id="officeStudentTableBody"></tbody>

                </table>
                        </div>

            <div class="office-student-pagination">
                <span id="officeStudentPageInfo">
                    Showing 0–0 of 0 students
                </span>

                <div class="office-student-pagination-actions">
                    <button type="button" id="officeStudentPrevPage" disabled>
                        Previous
                    </button>

                    <span id="officeStudentPageNumber">Page 1</span>

                    <button type="button" id="officeStudentNextPage" disabled>
                        Next
                    </button>
                </div>
            </div>
        `;

        const tableBody =
            document.getElementById("officeStudentTableBody");

        const pageInfo =
            document.getElementById("officeStudentPageInfo");

        const pageNumber =
            document.getElementById("officeStudentPageNumber");

        const prevPageButton =
            document.getElementById("officeStudentPrevPage");

        const nextPageButton =
            document.getElementById("officeStudentNextPage");

        const startRecord = students.length === 0
            ? 0
            : (currentOfficeStudentPage - 1) * officeStudentsPerPage + 1;

        const endRecord = Math.min(
            currentOfficeStudentPage * officeStudentsPerPage,
            students.length
        );

        pageInfo.textContent =
            `Showing ${startRecord}–${endRecord} of ${students.length} students`;

        pageNumber.textContent =
            `Page ${currentOfficeStudentPage} of ${totalOfficeStudentPages}`;

        prevPageButton.disabled = currentOfficeStudentPage === 1;

        nextPageButton.disabled =
            currentOfficeStudentPage === totalOfficeStudentPages;

        prevPageButton.addEventListener("click", () => {
            if (currentOfficeStudentPage > 1) {
                loadOfficeStudentRecords(currentOfficeStudentPage - 1);
            }
        });

        nextPageButton.addEventListener("click", () => {
            if (currentOfficeStudentPage < totalOfficeStudentPages) {
                loadOfficeStudentRecords(currentOfficeStudentPage + 1);
            }
        });

        if (students.length === 0) {

            tableBody.innerHTML = `
                <tr>
                    <td colspan="6">No student records found.</td>
                </tr>
            `;

        } else {

            const startIndex =
                (currentOfficeStudentPage - 1) * officeStudentsPerPage;

            const paginatedStudents = students.slice(
                startIndex,
                startIndex + officeStudentsPerPage
            );

            tableBody.innerHTML = paginatedStudents.map(student => {

                const fullName = [
                    student.first_name,
                    student.middle_initial
                        ? student.middle_initial + "."
                        : "",
                    student.last_name
                ].filter(Boolean).join(" ");

                return `
                    <tr>
                        <td>${escapeHTML(student.student_id)}</td>
                        <td>${escapeHTML(fullName)}</td>
                        <td>${escapeHTML(student.program_code)}</td>
                        <td>Year ${escapeHTML(student.year_level)}</td>
                        <td>${escapeHTML(student.status)}</td>
                        <td>
                            <div class="office-table-actions">

                                <button
                                    type="button"
                                    class="btn-primary office-view-student"
                                    data-student-id="${escapeHTML(student.student_id)}"
                                >
                                    View
                                </button>

                                <button
                                    type="button"
                                    class="btn-secondary office-edit-student"
                                    data-student-id="${escapeHTML(student.student_id)}"
                                >
                                    Edit
                                </button>

                            </div>
                        </td>
                    </tr>
                `;

            }).join("");

        }

        // View Student Clearance
        document.querySelectorAll(".office-view-student")
            .forEach(button => {

                button.addEventListener("click", function () {

                    const studentId = this.dataset.studentId;

                    const searchInput =
                        document.getElementById("officeDeskStudentId");

                    searchInput.value = studentId;

                    document.getElementById("officeDeskSearchForm")
                        .requestSubmit();

                });

            });

            // Edit Student Clearance
            document.querySelectorAll(".office-edit-student")
                .forEach(button => {

                    button.addEventListener("click", function () {

                        const studentId = this.dataset.studentId;

                        const searchInput =
                            document.getElementById("officeDeskStudentId");

                        searchInput.value = studentId;

                        document.getElementById("officeDeskSearchForm")
                            .requestSubmit();

                    });

                });

    } catch (error) {

        console.error("Unable to load office student records:", error);

        tableContainer.innerHTML = `
            <p class="error-message">
                Unable to load student records.
            </p>
        `;

    }

}


// Run when the page opens
restoreSession();
