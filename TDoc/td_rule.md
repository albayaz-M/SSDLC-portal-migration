# AI Agent DFD Creation Guidelines - OWASP Threat Dragon

**Objective:** Create valid, compliant, and security-focused Data Flow Diagrams (DFDs) using OWASP Threat Dragon.

This document provides precise, actionable rules for DFD creation. All rules are fully aligned with official Threat Dragon documentation and industry best practices.

---

## 1. DFD Element Definitions (Threat Dragon-Compliant)

### 1.1 Actor (External Entity)
- **Symbol:** Rectangle
- **Represents:** External systems, users, third parties, or different roles/permission levels
- **STRIDE Applicability:** Primarily Spoofing and Repudiation
- **When to Add Multiple Actors:** Different user roles (admin, user, guest) or various attack vectors

### 1.2 Process
- **Symbol:** Circle
- **Represents:** Operations, pages, API endpoints, services, modules, or any action
- **Scope:** MUST contain ALL pages, endpoints, and API calls executed during the module flow
- **STRIDE Applicability:** All STRIDE threats apply (Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege)
- **Key Rule:** Include every possible action, endpoint, or page associated with the module

### 1.3 Data Store
- **Symbol:** Two parallel lines
- **Represents:** Databases (Cosmos DB), file systems, bucket storage, queues, email servers, etc.
- **STRIDE Applicability:** Tampering, Repudiation, Information Disclosure, Denial of Service
- **Placement:** Place near the processes that use them

### 1.4 Data Flow
- **Symbol:** Arrow with direction indicator
- **Rule:** MUST connect exactly two elements
- **Label Requirements:** Describe BOTH payload AND protocol (e.g., "User credentials over HTTPS")
- **Direction Rules:**
  - Flow from Left to Right (primary direction)
  - Right to Left only for callbacks or external services (email, SMS)
- **Properties to Set:**
  - `isEncrypted: true` for HTTPS, mTLS, or other encrypted protocols
  - `isOverPublicNetwork: true` when crossing Internet boundaries
- **Bi-Directional Flows:** Use a single data flow with bi-directional toggle; do NOT create two separate flows

### 1.5 Trust Boundary
- **Symbol:** Dashed line (box or curve)
- **Represents:** Trust level separation (Internet, DMZ, Internal VPC, etc.)
- **Scope Behavior:** Components INSIDE a trust boundary become out-of-scope
- **Rule:** Place components NOT requiring testing inside trust boundaries

---

## 2. Layout and Placement Rules

### 2.1 Flow Direction
- **Primary Direction:** Left to Right (Left → Right)
- **Secondary Direction:** Top to Bottom is acceptable if needed for clarity
- **Exception:** Right to Left flows allowed ONLY for callbacks, external services (email, SMS)
- **Consistency:** Maintain consistent direction throughout the diagram

### 2.2 Element Placement
- **Actors:** Place at the edges of the diagram (left for users, external systems on boundaries)
- **Processes:** Center system processes and keep them organized
- **Data Stores:** Place near the processes that use them
- **Parallel Processes:** 
  - If parallel processes lead to a next process in the flow, place them vertically centered
  - If parallel processes do NOT lead to a next flow, use horizontal alignment (top, bottom, or both)
  - Keep vertical alignment straight for clarity
- **Line Crossing:** Minimize line crossings; use vertices for clean routing

### 2.3 System Boundary
- **Requirement:** A system-level trust boundary MUST enclose ALL internal components
- **External Actors:** MUST remain outside the system boundary
- **Out-of-Scope Components:** Place inside trust boundaries (marked with dashed outline)

### 2.4 Visual Clarity and Routing (CRITICAL)
- **No Overlapping:** Data flow lines MUST NOT overlap or pass through any components (Actors, Processes, Data Stores)
- **Clean Routing:** Use vertices to route flows around components, creating clean paths
- **Visual Spacing:** Maintain adequate spacing between elements to prevent visual clutter
- **Human Readability:** The diagram MUST be easily understood by humans on first viewing
- **Avoid Disrupting Layout:** No flow line should visually disturb or confuse the diagram's logical flow
- **Line Clarity:** Each flow line should have a clear, unobstructed path from source to destination
- **Aesthetic Quality:** The final diagram should appear professional and organized, not chaotic or tangled
- **Guideline:** If a flow line cannot avoid an element, use multiple vertices to route cleanly around it

---

## 3. Data Flow Rules

### 3.1 Flow Validity
Every data flow MUST:
- Connect exactly two valid elements (Actor ↔ Process, Process ↔ Process, Process ↔ Data Store, etc.)
- Have a descriptive label including payload AND protocol
- Have clear directionality (indicated by arrow)
- Follow the established layout direction (Left-to-Right or Top-to-Bottom)

### 3.2 Flow Properties
- **Encrypted:** Set `isEncrypted: true` for HTTPS, mTLS, or other encryption protocols
- **Public Network:** Set `isOverPublicNetwork: true` when flow crosses Internet boundaries
- **Boundary Crossings:** Any flow crossing a trust boundary MUST be explicitly labeled with protocol and encryption status

### 3.3 Bi-Directional Flows
- **Rule:** Use a SINGLE data flow with bi-directional toggle enabled
- **DO NOT:** Create two separate data flows for bidirectional communication
- **Example Correction:**
  - ❌ Incorrect: Two separate flows (A→B and B→A)
  - ✅ Correct: Single flow with bi-directional toggle

---

## 4. Out-of-Scope Elements

### 4.1 Marking Rules
- **Eligible Elements:** Any process, data store, actor, or flow can be marked "Out of Scope"
- **Requirement:** MUST provide a reason (e.g., "Third-party service", "Internal component", "External API")
- **Representation:** Out-of-scope elements display with a dashed outline
- **Effect:** Threat generation is DISABLED for marked out-of-scope elements
- **Placement:** Out-of-scope components should be placed inside trust boundaries

### 4.2 Common Out-of-Scope Reasons
- Third-party services or external vendors
- Internal legacy systems
- External APIs (Google, AWS, etc.)
- Already-tested components
- Non-security-critical functions

---

## 5. Process Descriptions (MANDATORY)

### 5.1 Description Requirements
Every process MUST have a detailed description including:

#### 5.1.1 For Pages:
- Page use case and functionality
- Input URL/route of the page
- User actions and inputs
- Data processed on the page

#### 5.1.2 For Endpoints/APIs:
- Endpoint use case and purpose
- Endpoint path (e.g., `/api/user/login`)
- User inputs and parameters
- Response data and format

#### 5.1.3 For Data Stores:
- Storage type (Cosmos DB, Bucket Storage, Email Server, etc.)
- Data stored and its sensitivity
- Access methods
- Retention policies

#### 5.1.4 For Other Components:
- Add relevant details specific to the component type
- Include any security-relevant information

---

## 6. Threat Modeling Rules (STRIDE-Based)

### 6.1 STRIDE Threat Mapping by Element Type

| Element Type | Applicable STRIDE Threats |
|---|---|
| **Actor** | Spoofing, Repudiation |
| **Process** | Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege |
| **Data Store** | Tampering, Repudiation, Information Disclosure, Denial of Service |
| **Data Flow** | Tampering, Information Disclosure, Denial of Service |

### 6.2 Adding Threats
For each threat identified, you MUST include:

**Mandatory Fields:**
- `Title`: Clear, descriptive threat name
- `Threat Type`: Select from STRIDE (Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege)

**Recommended Fields:**
- `Description`: Detailed explanation of the threat
- `CVSS Score`: Quantified severity using CVSS v3.1 (0-10)
- `Severity`: Set to Low, Medium, High, or Critical based on CVSS and business impact
- `Mitigation Status`: Open or Mitigated
- `Mitigation Details`: How it's mitigated (if Mitigated) or how to mitigate (if Open)

### 6.3 Threat Severity Guidelines
- **Critical (9.0-10.0):** Complete system compromise, data breach, or loss of control
- **High (7.0-8.9):** Significant impact on system functionality or data confidentiality
- **Medium (4.0-6.9):** Moderate impact; workarounds available
- **Low (0.1-3.9):** Minimal impact on operations

### 6.4 Visual Indicators
- Elements with open (unmitigated) threats are highlighted in RED
- All red elements MUST be addressed before diagram approval

---

## 7. Editing & Tool Usage Rules

- **Add Elements:** Use the left panel selector to add Actors, Processes, Data Stores, Data Flows, and Trust Boundaries
- **Edit Properties:** Select any element to view and edit its properties
- **Delete Elements:** Use the red remove icon to delete selected elements
- **Alignment:** Toggle gridlines for precise element alignment
- **Routing:** Use vertices to clean up data flow routing lines

---

## 8. DFD Quality Validation Checklist (Final Review)

Before finalizing the DFD, verify ALL of the following:

### Element Requirements
- [ ] All Actors are clearly defined with roles/types
- [ ] All Processes include comprehensive descriptions (pages, endpoints, functionality)
- [ ] All Data Stores are properly identified (database type, sensitive data)
- [ ] All Data Flows have descriptive labels (payload + protocol)

### Layout Requirements
- [ ] Flows follow Left-to-Right direction (or Top-to-Bottom with justification)
- [ ] Actors are positioned at diagram edges
- [ ] Processes are centered and organized logically
- [ ] Parallel processes are properly aligned (vertically centered or horizontal)
- [ ] No unnecessary line crossings; routing is clean
- [ ] System-level trust boundary encloses all internal components
- [ ] NO flow lines overlap or pass through any components
- [ ] All flow lines are routed cleanly using vertices where needed
- [ ] Adequate spacing maintained between all elements (no visual clutter)
- [ ] Diagram is easily readable and understandable to humans
- [ ] Overall layout appears professional and organized (not chaotic)

### Data Flow Requirements
- [ ] NO dangling data flows (all flows connect two elements)
- [ ] All flows have clear directional arrows
- [ ] Boundary crossings are explicitly labeled with protocol/security context
- [ ] Bi-directional flows use single flow with toggle (NOT two separate flows)
- [ ] Encrypted flows are marked `isEncrypted: true`
- [ ] Public network flows are marked `isOverPublicNetwork: true`

### Threat Modeling Requirements
- [ ] All in-scope elements have threats identified
- [ ] All threats include Mandatory Fields (Title, Threat Type)
- [ ] All threats include Recommended Fields (Description, CVSS Score, Severity, Mitigation)
- [ ] All Severity levels are justified with business context
- [ ] NO red (unmitigated) elements remain
- [ ] Out-of-scope elements have clear justifications

### Completeness Checks
- [ ] All out-of-scope elements are marked with reasons
- [ ] Trust boundaries clearly separate trust levels
- [ ] All processes have detailed descriptions
- [ ] All data flows clearly describe payload and protocol
- [ ] Diagram is self-explanatory to external security reviewers

---

**Note:** This DFD is INVALID until all checklist items are marked as complete. Red elements (open threats) MUST be mitigated or marked out-of-scope with justification.
