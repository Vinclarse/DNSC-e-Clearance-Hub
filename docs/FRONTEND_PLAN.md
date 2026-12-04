# Frontend Plan — DNSC e-Clearance Hub (Track A)

**Audience:** Front-end / QA member (and anyone designing screens)  
**Stack:** Plain HTML + CSS + JavaScript only (no Vite, no React, no npm UI framework)  
**Rule:** The browser talks **only** to the Hub REST API — never to SQLite or drop-folder files  
**Status:** Instructions / design plan only — not implemented yet

---

## 1. Goal of the frontend (R8)

Deliver a **mobile-friendly web client (PWA)** with **one view per role**:

| Role | Who uses it | Main job on screen |
|------|-------------|--------------------|
| Student | Enrolled students | See CLEARED/HOLD, get QR slip |
| Staff | Library / Accounting / Student Affairs / Registrar desk | Sign off, hold, SA form, verify slip, view reports |
| Admin | Hub administrator | Sync, rejects, audit, full reports |

Emerging tech (frontend side):

1. **PWA** — installable on phone (`manifest.json` + service worker)  
2. **QR clearance slip** — show QR + short code after issue; staff can verify  

---

## 2. Suggested file layout (when you build later)

Put everything under `client/` (served by the Hub as static files):

```text
client/
  index.html          # shell: brand + login + role app area
  styles.css          # layout, mobile-first, status colors
  app.js              # routing by role, API calls, render views
  manifest.json       # PWA install metadata
  sw.js               # service worker (cache static assets only — not API)
  icon.svg            # app icon
```

**Single-page approach (recommended for this course):**  
One `index.html`. After login, JavaScript shows/hides sections (tabs) based on `user.role`. No page reloads required.

Alternative (also fine): separate HTML files per role (`student.html`, `staff.html`, `admin.html`) if the team prefers clearer ownership — still plain JS calling the same APIs.

---

## 3. Screen inventory (what to design)

Design these screens/sections. Wireframes on paper or Figma are enough for Week 15; build them in Week 16–17.

### Screen A — Login

**Who:** everyone (logged out)

**UI elements**
- Brand / product name: **DNSC e-Clearance Hub** (hero-level, not tiny nav text)
- Short line: clearance status on any phone
- Username field
- Password field
- Log in button
- Error message area (wrong password, network down)
- Optional demo hint for raters (demo accounts only — remove or hide for final if instructor prefers)

**Functions to implement**
- `login(username, password)` → `POST /api/v1/auth/login`
- Store `access_token` + `user` in `localStorage` (or sessionStorage)
- On success → open role home based on `user.role`
- On failure → show API error text

**Empty / error states**
- Blank fields → “Enter username and password”
- 401 → “Invalid credentials”
- Network error → “Cannot reach Hub”

---

### Screen B — App shell (after login)

**Who:** all logged-in users

**UI elements**
- Top bar: display name, role, office (if staff), student ID (if student)
- Log out button
- Tab / nav buttons (role-dependent — see below)
- Main content area for the active tab

**Functions**
- `logout()` — clear token/user, return to Login
- `authHeaders()` — attach `Authorization: Bearer <token>`
- `api(path, options)` — shared fetch helper; on 401 send user back to Login
- Show only tabs allowed for the current role

**Nav by role**

| Tab ID | Label | student | staff | admin |
|--------|-------|:-------:|:-----:|:-----:|
| clearance | My clearance / Look up | yes | yes* | yes* |
| staff | Office desk | — | yes | yes |
| reports | Reports | — | yes | yes |
| deadline | Deadline | yes | yes | yes |
| verify | Verify slip | yes | yes | yes |
| admin | Admin | — | — | yes |

\* Staff/admin “clearance” = look up by student ID, not “me only”.

---

### Screen C — Student clearance (“My clearance”)

**Who:** student (primary); admin may use look-up instead

**UI elements**
- Student name, ID, program, year
- Overall status pill: **CLEARED** (green) or **HOLD** (red)
- Four office cards: Library, Accounting, Student Affairs, Registrar  
  - Each: status + reason (or “No issues”)
- List of overall HOLD reasons (if any)
- Button: **Issue QR clearance slip** (enabled only if overall = CLEARED)
- Slip panel: QR image, short code, expiry time

**Functions**
- `loadMyClearance()` → `GET /api/v1/students/me/clearance`
- `issueSlip()` → `POST /api/v1/slips/issue` with `{}` (student’s own ID from token)
- Render QR from the returned `code` (e.g. QR image URL or a small JS QR library later)
- Disable issue button when status is HOLD; show message why

**Empty / error states**
- 404 — student not synced yet (“No record in Hub — ask staff”)
- HOLD — show reasons; hide or disable slip
- Expired token — redirect to login

**Rater demo path:** Log in as student → see status → (if cleared) issue QR.

---

### Screen D — Staff / admin clearance look-up

**Who:** staff, admin

**UI elements**
- Student ID input (`YYYY-NNNNN`)
- Look up button
- Same clearance card layout as Screen C (read-only here, or link to Office desk)

**Functions**
- `lookupClearance(studentId)` → `GET /api/v1/students/{id}/clearance`
- Validate ID format on the client before calling API (allow-list UX; server still validates)

---

### Screen E — Office desk (sign off / hold)

**Who:** staff, admin

**UI elements**
- Office dropdown: `library` | `accounting` | `student_affairs`  
  - Default to logged-in staff’s `user.office` when set
- Student ID input
- Reason field (required for HOLD)
- Buttons: **Sign off** | **Put on HOLD**
- Result panel: updated clearance card after action

**Student Affairs sub-form (same screen or subsection)**
- Checkboxes: Org membership OK, Equipment returned
- Notes textarea
- Save Student Affairs button

**Functions**
- `signOff(office, studentId, reason?)` → `POST /api/v1/offices/{office}/signoff`
- `putHold(office, studentId, reason)` → `POST /api/v1/offices/{office}/hold`
- `saveStudentAffairs(studentId, payload)` → `PUT /api/v1/student-affairs/{id}`
- If API returns 403 (“wrong office”) → show clear message: staff may only act for their office
- After success → refresh/show clearance result

**Validation (client-side)**
- HOLD without reason → block submit, show “Reason required”
- Empty student ID → block submit

**Rater demo path:** Staff login → enter a student on HOLD → sign off → status updates.

---

### Screen F — Reports

**Who:** staff, admin

**UI elements**
- Short note: “Student IDs are masked in exports”
- Buttons: **JSON** | **CSV** | **XML**
- Output area (`<pre>`) or download link

**Functions**
- `exportReport(format)` → `GET /api/v1/reports/clearance?format=json|csv|xml`
- Display text in panel; optional “Copy” or “Download .csv/.xml/.json”

**Rater demo path:** View a report (instructors especially care about formats + masking).

---

### Screen G — Deadline

**Who:** all logged-in users

**UI elements**
- From date, working days count
- Computed deadline (large, readable)
- List of skipped PH holidays

**Functions**
- `loadDeadline()` → `GET /api/v1/deadline`
- Loading state while holidays API is contacted through the Hub
- 502 handling: “Holiday service unavailable — try again”

---

### Screen H — Verify slip

**Who:** all logged-in users (and useful at office counter)

**UI elements**
- Input for slip code (paste from QR)
- Verify button
- Result: valid/invalid, student ID, overall status, offices, expiry

**Functions**
- `verifySlip(code)` → `POST /api/v1/slips/verify`
- Show success or “Invalid / expired / not found”

**Design note:** QR on the student phone encodes the **code** string; staff types or scans that code here.

---

### Screen I — Admin console

**Who:** admin only

**UI elements**
- Button: Sync Registrar  
- Button: Import rejects  
- Button: Audit log  
- Output panel for JSON results

**Functions**
- `syncRegistrar()` → `POST /api/v1/admin/sync-registrar`
- `loadRejects()` → `GET /api/v1/admin/rejects`
- `loadAudit()` → `GET /api/v1/admin/audit`
- Pretty-print JSON in the panel (readable for demo)

---

## 4. Function checklist (frontend JS)

Implement these as named functions (or module sections) so QA can test them one by one:

| # | Function | Screen | API |
|---|----------|--------|-----|
| 1 | `login` | A | POST `/auth/login` |
| 2 | `logout` | B | local only |
| 3 | `api` / `authHeaders` | all | — |
| 4 | `loadMyClearance` | C | GET `/students/me/clearance` |
| 5 | `lookupClearance` | D | GET `/students/{id}/clearance` |
| 6 | `renderClearanceCard` | C/D/E | — (UI helper) |
| 7 | `issueSlip` | C | POST `/slips/issue` |
| 8 | `renderQr` | C | — (UI helper) |
| 9 | `signOff` | E | POST `/offices/{office}/signoff` |
| 10 | `putHold` | E | POST `/offices/{office}/hold` |
| 11 | `saveStudentAffairs` | E | PUT `/student-affairs/{id}` |
| 12 | `exportReport` | F | GET `/reports/clearance` |
| 13 | `loadDeadline` | G | GET `/deadline` |
| 14 | `verifySlip` | H | POST `/slips/verify` |
| 15 | `syncRegistrar` | I | POST `/admin/sync-registrar` |
| 16 | `loadRejects` | I | GET `/admin/rejects` |
| 17 | `loadAudit` | I | GET `/admin/audit` |
| 18 | `registerServiceWorker` | boot | — (PWA) |

---

## 5. Design rules (keep it simple and course-friendly)

### Visual
- One clear brand on the first screen: **DNSC e-Clearance Hub**
- Mobile-first: readable on a phone width (~360px)
- Status colors: green = CLEARED, red/warm = HOLD
- Avoid dashboard clutter: each tab does **one job**
- No need for a component library or Vite

### UX for raters (Week 17–18)
Raters will typically try:
1. Student login → check clearance  
2. Staff login → sign off / hold  
3. View a report  

Make those three paths obvious within 30 seconds of opening the site.

### Accessibility basics
- Labels on every input  
- Buttons with clear text (not icon-only)  
- Error text next to the action that failed  

### Security UX (frontend)
- Never store passwords  
- Never call Registrar mock or open the DB from the browser  
- On 401/403, show a human message  
- Do not put API keys in frontend code  

---

## 6. PWA checklist (emerging tech #2)

| Item | What to design/do |
|------|-------------------|
| `manifest.json` | name, short_name, start_url `/`, display `standalone`, theme color, icon |
| `sw.js` | Cache static files only (`index.html`, CSS, JS, icon). **Do not cache API responses** as source of truth |
| Installability | Works over localhost or HTTPS |
| Offline | Optional: show “You are offline — status may be outdated” if fetch fails |

---

## 7. Wireframe order (draw these first)

1. Login  
2. Student clearance + QR panel  
3. Office desk (sign off / hold + SA form)  
4. Reports  
5. Verify slip  
6. Admin console  
7. Deadline (simple)  

Screenshot these later for **Appendix H — User guide**.

---

## 8. Dependency on backend (coordinate with API + Security)

Frontend cannot finish alone. Agree these contracts early (Week 15 API spec):

- Login response shape: `{ access_token, user: { role, office, student_id, firstname, lastname } }`
- Clearance response shape: `{ student_id, name, overall, offices: { library, accounting, student_affairs, registrar } }`
- Slip issue shape: `{ code, expires_at, ... }`
- Error shape: `{ detail: "..." }` (FastAPI-style is fine)

Until those endpoints exist, frontend can:
- Build static HTML/CSS layouts  
- Use **mock JSON** in JS temporarily  
- Swap mocks for real `fetch` in Week 16–17  

---

## 9. QA test ideas for the UI (feeds R17)

| Test | Steps | Expected |
|------|-------|----------|
| Student sees own status | Login as student → My clearance | Card + overall status |
| Student cannot open admin | Login as student | No Admin tab |
| Staff wrong office blocked | Library staff holds Accounting | 403 message |
| HOLD needs reason | Hold with empty reason | Client blocks or 422 |
| Slip only when CLEARED | Student on HOLD clicks Issue | Disabled or 409 message |
| Verify bad code | Enter garbage code | Invalid / not found |
| Report masked IDs | Export JSON/CSV/XML | IDs like `2026-***17` |
| Logout | Click log out | Back to login; token cleared |
| Mobile layout | Open on phone width | Usable without horizontal scroll |

---

## 10. What frontend does **not** design/build

Leave these to other roles (do not invent parallel UIs for them):

- Drop-folder import automation (Data role — scripts)  
- HMAC manifest verification UI (not required; backend rejects bad files)  
- Direct Registrar mock browsing  
- Database admin tools (SQLite browsers)  

---

## 11. Suggested build sequence for Front-end / QA

1. `index.html` + `styles.css` shell + Login layout  
2. `api()` helper + login/logout  
3. Student clearance view  
4. Office desk (sign off / hold)  
5. Reports + Deadline + Verify  
6. Admin console  
7. QR rendering + PWA manifest/sw  
8. Mobile polish + Appendix H screenshots  
9. UI tests with the team’s test report  

---

## 12. Demo script (for your own dry run)

1. Open Hub URL on a phone or narrow browser  
2. Login `student` demo account → show CLEARED/HOLD  
3. If CLEARED → Issue QR → show code  
4. Logout → login `lib.staff` → look up student → Sign off or Hold  
5. Open Reports → show masked CSV/JSON/XML  
6. Verify slip with the code from step 3  
7. (Optional) Admin → rejects / audit  

Time target: under 3 minutes for raters.

---

*Use this document as the frontend checklist for Weeks 15–17. Update it only when the API contract or role tabs change.*
